"""The main graph's routes, with a fake LLM and a fake search tool; the fine calculator is the real tool."""

import unittest
from pathlib import Path

import yaml

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableLambda
from langchain_core.tools import tool
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import BaseModel, Field

from backend.graph.nodes.check import cited_articles
from backend.graph.state import GraphInput, GraphResources
from backend.graph.workflow import build_graph
from backend.history import Message, format_history, recent
from backend.tools.calculate_max_fine import fine_tool

BASELINE = yaml.safe_load(Path("experiments/serving/baseline.yaml").read_text(encoding="utf-8"))  # its texts, so they are tested too
SETTINGS = {
	"schemas": BASELINE["schemas"],
	"tools": BASELINE["tools"],
	"max_sub_questions": 2,
	"citation_retries": 1,
	"history": {"max_messages": 4, "max_chars": 100},
	"prompts": {
		"analyse": "{history}\n{question}",
		"decompose": "{question} ({max_sub_questions})",
		"research": "{question}",
		"answer": "{history}\n{question}\n{results}",
		"answer_retry": "Nincs a találatokban: {articles}",
		"refuse": "Témán kívül: {history}\n{question}",
	},
	"templates": {**BASELINE["templates"], "citation_warning": "Figyelem: {articles}"},
}

FINE_ENTRIES = [{"kind": "fine_calculator", "article": "99", "reviewed": True, "data": {"tiers": [{
	"id": "prohibited_practice", "description": "Tiltott gyakorlat", "source": "(3)", "cap_eur": 35_000_000,
	"turnover_percent": 7, "large": "higher", "sme": "lower", "small_mid_cap": "higher", "size_rule_sources": ["(6)"],
}, {
	"id": "incorrect_information", "description": "Helytelen információ", "source": "(5)", "cap_eur": 7_500_000,
	"turnover_percent": 1, "large": "higher", "sme": "lower", "small_mid_cap": "lower", "size_rule_sources": ["(6)", "(6a)"],
}]}}]


@tool(response_format="content_and_artifact")
def search_ai_act(query: str) -> tuple[str, dict]:
	"""A fake search: Article 5 for prohibited practices, Article 26 for anything else."""
	article = "5" if "tiltott" in query else "26"
	return f"### {article}. cikk", {"articles": [{"article": article, "article_title": "Cím", "score": 0.9, "chunks": []}]}


class FakeLLM(BaseChatModel):
	"""Routes by `analysis`, splits into `sub_questions`, searches each question (or makes the calls in `calls`),
	and writes the `answers` in turn. Records the prompt of each analyse call and the messages of each answer call."""

	analysis: dict = Field(default_factory=lambda: {"in_scope": True, "multi_part": False})
	sub_questions: list[str] = Field(default_factory=list)
	calls: dict[str, list[dict]] = Field(default_factory=dict)  # tool calls by question
	answers: list[str] = Field(default_factory=lambda: ["Az 5. cikk (1) bekezdése szerint tilos."])
	answer_prompts: list[list[BaseMessage]] = Field(default_factory=list)
	analyse_prompts: list[str] = Field(default_factory=list)

	@property
	def _llm_type(self) -> str:
		return "fake"

	def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
		if kwargs.get("tools"):  # research
			question = str(messages[-1].content)
			calls = self.calls.get(question, [{"name": "search_ai_act", "args": {"query": question}}])
			message = AIMessage(content="", tool_calls=[{**call, "id": str(index)} for index, call in enumerate(calls)])
		else:  # answer
			self.answer_prompts.append(messages)
			message = AIMessage(content=self.answers[min(len(self.answer_prompts), len(self.answers)) - 1])
		return ChatResult(generations=[ChatGeneration(message=message)])

	def bind_tools(self, tools, **kwargs):  # type: ignore[override]
		return self.bind(tools=[t.name for t in tools])

	def with_structured_output(self, schema: type[BaseModel], *, include_raw=False, **kwargs):  # type: ignore[override]
		def answer(prompt) -> BaseModel:
			if "in_scope" in schema.model_fields:
				self.analyse_prompts.append(prompt.to_string())
				return schema(**self.analysis)
			return schema(sub_questions=self.sub_questions)
		return RunnableLambda(answer)


def run(question: str, llm: FakeLLM, history: list[Message] | None = None) -> dict:
	context = GraphResources(llm=llm, tools=[search_ai_act, fine_tool(FINE_ENTRIES, SETTINGS)], settings=SETTINGS)
	graph_input = GraphInput(question=question) if history is None else GraphInput(question=question, history=history)
	return build_graph().invoke(graph_input, context=context)


class RouteTest(unittest.TestCase):
	def test_out_of_scope_is_replied_to_without_research(self):
		llm = FakeLLM(analysis={"in_scope": False, "multi_part": False}, answers=["Ebben nem tudok segíteni."])
		result = run("Mennyi a társasági adó?", llm, HistoryTest.TURN)
		self.assertEqual((result["route"], result["answer"]), ("out_of_scope", "Ebben nem tudok segíteni."))
		self.assertEqual(result["research"], [])
		[[prompt]] = llm.answer_prompts  # one LLM call, with the refuse prompt and the history
		self.assertIn("Témán kívül:", str(prompt.content))
		self.assertIn(format_history(HistoryTest.TURN, SETTINGS["templates"]), str(prompt.content))
		self.assertIn("Mennyi a társasági adó?", str(prompt.content))

	def test_single_question_is_researched_once_and_checked(self):
		result = run("Mik a tiltott gyakorlatok?", FakeLLM())
		self.assertEqual((result["route"], result["sub_questions"]), ("single", ["Mik a tiltott gyakorlatok?"]))
		[record] = result["research"]
		self.assertEqual(record["calls"][0]["tool"], "search_ai_act")
		self.assertEqual(record["calls"][0]["artifact"]["articles"][0]["article"], "5")
		self.assertEqual(result["answer"], "Az 5. cikk (1) bekezdése szerint tilos.")
		self.assertEqual(result["check"], {"cited": ["5"], "unsupported": [], "retries": 0, "retry": False})

	def test_multi_part_question_is_researched_per_sub_question_up_to_the_limit(self):
		llm = FakeLLM(
			analysis={"in_scope": True, "multi_part": True},
			sub_questions=["Mik a tiltott gyakorlatok?", "Mi az alkalmazó kötelezettsége?", "Mikortól?"],
			answers=["Az 5. és a 26. cikk szerint."],
		)
		result = run("Mi tilos, és mi az alkalmazó dolga?", llm)
		self.assertEqual(result["route"], "multi_part")
		self.assertEqual(result["sub_questions"], ["Mik a tiltott gyakorlatok?", "Mi az alkalmazó kötelezettsége?"])
		self.assertEqual(sorted(r["question"] for r in result["research"]), sorted(result["sub_questions"]))
		self.assertEqual(result["check"]["cited"], ["5", "26"])
		self.assertEqual(result["check"]["unsupported"], [])
		prompt = str(llm.answer_prompts[0][0].content)
		self.assertIn("## Részkérdés: Mik a tiltott gyakorlatok?", prompt)
		self.assertIn("## Részkérdés: Mi az alkalmazó kötelezettsége?", prompt)

	def test_failed_citation_is_retried_and_corrected(self):
		llm = FakeLLM(answers=["A 6. cikk szerint tilos.", "Az 5. cikk szerint tilos."])
		result = run("Mik a tiltott gyakorlatok?", llm)
		self.assertEqual(len(llm.answer_prompts), 2)
		self.assertEqual(llm.answer_prompts[1][-1].content, "Nincs a találatokban: 6. cikk")
		self.assertEqual(llm.answer_prompts[1][-2].content, "A 6. cikk szerint tilos.")  # the answer it rewrites
		self.assertEqual(result["answer"], "Az 5. cikk szerint tilos.")
		self.assertEqual(result["check"], {"cited": ["5"], "unsupported": [], "retries": 1, "retry": False})

	def test_failed_citation_after_the_last_retry_goes_out_with_a_warning(self):
		llm = FakeLLM(answers=["A 6. cikk szerint tilos."])
		result = run("Mik a tiltott gyakorlatok?", llm)
		self.assertEqual(len(llm.answer_prompts), 2)  # the answer and one retry
		self.assertEqual(result["answer"], "A 6. cikk szerint tilos.\n\nFigyelem: 6. cikk")
		self.assertEqual(result["check"]["unsupported"], ["6"])

	def test_fine_question_calls_the_calculator_and_its_sources_count_as_retrieved(self):
		question = "Mekkora a bírság egy 2 milliárd eurós cégnek tiltott gyakorlatért?"
		llm = FakeLLM(
			calls={question: [
				{"name": "calculate_max_fine", "args": {"tier_id": "prohibited_practice", "company_size": "large", "turnover_eur": 2e9}},
			]},
			answers=["A felső határ 140 000 000 euró (99. cikk (3) bekezdés)."],
		)
		result = run(question, llm)
		[call] = result["research"][0]["calls"]
		self.assertEqual(call["artifact"]["max_fine_eur"], 140_000_000)
		self.assertEqual(result["check"]["unsupported"], [])


class HistoryTest(unittest.TestCase):
	TURN: list[Message] = [
		{"role": "user", "text": "Mekkora a bírság tiltott gyakorlatért?"},
		{"role": "assistant", "text": "A felső határ 35 000 000 euró (99. cikk)."},
	]

	def test_analyse_and_answer_see_the_history(self):
		llm = FakeLLM()
		run("És ha kkv?", llm, self.TURN)
		history = format_history(self.TURN, SETTINGS["templates"])
		self.assertIn("Kérdés: Mekkora a bírság tiltott gyakorlatért?\n\nVálasz: A felső határ", history)
		self.assertIn(history, llm.analyse_prompts[0])
		self.assertIn(history, str(llm.answer_prompts[0][0].content))

	def test_without_history_the_prompts_say_so(self):
		llm = FakeLLM()
		run("Mik a tiltott gyakorlatok?", llm)
		self.assertIn(SETTINGS["templates"]["no_history"], llm.analyse_prompts[0])
		self.assertIn(SETTINGS["templates"]["no_history"], str(llm.answer_prompts[0][0].content))

	def test_at_most_max_messages_are_kept_newest_last(self):
		messages: list[Message] = [{"role": "user", "text": str(n)} for n in range(6)]
		self.assertEqual([m["text"] for m in recent(messages, {"max_messages": 4, "max_chars": 100})], ["2", "3", "4", "5"])

	def test_the_message_crossing_max_chars_is_cut_and_older_ones_dropped(self):
		messages: list[Message] = [{"role": "user", "text": "a" * 5}, {"role": "assistant", "text": "b" * 8}, {"role": "user", "text": "c" * 4}]
		self.assertEqual([m["text"] for m in recent(messages, {"max_messages": 15, "max_chars": 10})], ["bbbbbb…", "cccc"])
		self.assertEqual([m["text"] for m in recent(messages, {"max_messages": 15, "max_chars": 12})], ["bbbbbbbb", "cccc"])

	def test_zero_limits_keep_nothing(self):
		self.assertEqual(recent(self.TURN, {"max_messages": 0, "max_chars": 100}), [])
		self.assertEqual(recent(self.TURN, {"max_messages": 15, "max_chars": 0}), [])


class ToolTest(unittest.TestCase):
	def call(self, args: dict):
		return fine_tool(FINE_ENTRIES, SETTINGS).invoke({"type": "tool_call", "id": "1", "name": "calculate_max_fine", "args": args})

	def test_a_missing_company_size_is_named(self):
		message = self.call({"tier_id": "prohibited_practice", "turnover_eur": 2e9})
		self.assertEqual(message.artifact["missing"], ["company_size"])
		self.assertIn("company_size", message.content)

	def test_an_unknown_tier_goes_back_as_an_error(self):
		message = self.call({"tier_id": "nope", "company_size": "sme"})
		self.assertIn("prohibited_practice", message.content)
		self.assertIsNone(message.artifact)

	def test_the_tiers_are_offered_as_choices(self):
		schema = convert_to_openai_tool(fine_tool(FINE_ENTRIES, SETTINGS))["function"]["parameters"]
		self.assertEqual(schema["properties"]["tier_id"]["enum"], ["prohibited_practice", "incorrect_information"])


class CitationTest(unittest.TestCase):
	def test_articles_in_lists_and_inflections(self):
		self.assertEqual(cited_articles("a 99. és 101. cikk, valamint az 5., 6a. vagy 7. cikkében"), ["99", "101", "5", "6a", "7"])

	def test_not_dates_or_points(self):
		self.assertEqual(cited_articles("2026. augusztus 2-től, az (1) bekezdés a) pontja, III. melléklet"), [])


if __name__ == "__main__":
	unittest.main()
