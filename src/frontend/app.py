"""The chat UI: a sidebar with the chats, the open chat, and under each answer the steps that led to it.

Run with: docker compose up frontend (http://localhost:8501)
"""

import logging

import streamlit as st

from frontend.chat import Chat, Question, Turn

# Streamlit configures only its own logger; this is for frontend.*. It reruns this file, but basicConfig runs only once.
logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)-7s %(name)s: %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger(__name__)

DISCLAIMER = "Az MI tévedhet. A válaszok tájékoztató jellegűek, nem minősülnek jogi tanácsnak; ellenőrizd a hivatkozott cikkeket."
NODES = {
	"analyse": "Kérdés elemzése",
	"refuse": "Válasz",
	"decompose": "Részkérdésekre bontás",
	"research": "Keresés",
	"answer": "Válasz megírása",
	"check": "Hivatkozások ellenőrzése",
}
ROUTES = {"out_of_scope": "nem az AI Actre vonatkozik", "single": "egy kérdés", "multi_part": "több részkérdés"}
REFRESH_SECONDS = 0.3  # how often a pending answer is redrawn
# Waits for the rerun to enable the chat input, then focuses it; gives up after about 2 seconds.
FOCUS_INPUT = """<script>
(function focusInput(tries) {
	const input = document.querySelector('textarea[data-testid="stChatInputTextArea"]');
	if (input && !input.disabled) input.focus();
	else if (tries > 0) setTimeout(() => focusInput(tries - 1), 100);
})(20);
</script>"""


def step_label(step: dict) -> str:
	"""A finished node, with the gist of its output."""
	output = step["output"] or {}
	node: str = step["node"]
	label = NODES.get(node, node)
	if "route" in output:
		return f"{label}: {ROUTES.get(output['route'], output['route'])}"
	if "sub_questions" in output and node == "decompose":
		return f"{label}: {len(output['sub_questions'])} részkérdés"
	if "research" in output:
		record = output["research"][0]
		tools = ", ".join(call["tool"] for call in record["calls"]) or "nincs eszközhívás"
		return f"{label} ({tools}): {record['question']}"
	if "check" in output:
		check = output["check"]
		return f"{label}: {'újraírás' if check['retry'] else 'kész'}" if check["unsupported"] else f"{label}: rendben"
	return label


def show_steps_live(turn: Turn) -> None:
	# not a `with` block: leaving one marks the status complete, so each redraw would flash a tick
	status = st.status(NODES.get(turn.steps[-1]["node"], "") if turn.steps else "Indul…", state="running")
	for step in turn.steps:
		status.write(step_label(step))


def show_sources(sources: list[dict]) -> None:
	if not sources:
		st.write("Nincs találat.")
	for article in sources:
		st.markdown(f"**{article['article']}. cikk – {article['article_title']}** (pontszám: {article['score']:.3f})")
		for chunk in article["chunks"]:
			st.caption(f"`{chunk['id']}` · pontszám: {chunk['score']:.3f} · hivatkozások: {', '.join(chunk['refs'])}")
			st.text(chunk["text"])


def show_details(turn: Turn) -> None:
	"""The expander under a finished answer: route, sub-questions, tool calls, retrieved chunks, check."""
	result = turn.result or {}
	with st.expander("Lépések"):
		route, calls, found, check = st.tabs(["Útvonal", "Eszközhívások", "Találatok", "Ellenőrzés"])
		with route:
			st.markdown("\n".join(f"1. {step_label(step)}" for step in turn.steps))
			if result.get("route") == "multi_part":
				st.markdown("**Részkérdések:**\n" + "\n".join(f"- {question}" for question in result["sub_questions"]))
		with calls:
			research = result.get("research", [])
			if not research:
				st.write("Nem volt keresés.")
			for record in research:
				st.markdown(f"**Részkérdés:** {record['question']}")
				if not record["calls"]:
					st.write("Nincs eszközhívás.")
				for call in record["calls"]:
					st.markdown(f"`{call['tool']}`")
					st.json(call["args"])
					with st.container(height=250):
						st.text(call["content"])
		with found:
			show_sources(turn.sources)
		with check:
			if "check" in result:
				st.json(result["check"])
			else:
				st.write("Nem volt ellenőrzés.")


def show_turn(turn: Turn) -> None:
	if turn.error:
		st.error(turn.error)
	elif turn.done:
		st.markdown(turn.text)
		show_details(turn)
	else:
		show_steps_live(turn)
		if turn.text:
			st.markdown(turn.text + "▌")


@st.fragment(run_every=REFRESH_SECONDS)
def pending(turn: Turn) -> None:
	"""Redraws the answer as the chat's thread fills it in; once it is done, reruns the app to unlock the input."""
	if turn.done:
		st.session_state.focus_input = True
		st.rerun()
	show_turn(turn)


def new_chat() -> None:
	chats: list[Chat] = st.session_state.chats
	if chats[st.session_state.current].messages:  # an empty chat is reused
		chats.append(Chat())
		st.session_state.current = len(chats) - 1


def sidebar(chats: list[Chat]) -> None:
	with st.sidebar:
		st.button("Új beszélgetés", icon=":material/add:", on_click=new_chat, use_container_width=True)
		st.divider()
		for index in reversed(range(len(chats))):
			if st.button(
				f"{index + 1}. beszélgetés", key=f"chat-{index}", use_container_width=True,
				type="primary" if index == st.session_state.current else "secondary",
			):
				st.session_state.current = index
				st.rerun()


def main() -> None:
	st.set_page_config(page_title="AI Act chatbot", page_icon=":material/gavel:")
	if "chats" not in st.session_state:  # the chats live in the browser session only
		st.session_state.chats = [Chat()]
		st.session_state.current = 0
		logger.info("New browser session")
	chats: list[Chat] = st.session_state.chats
	chat = chats[st.session_state.current]
	sidebar(chats)

	if not chat.messages:
		st.title("AI Act chatbot")
		st.write("Kérdezz a mesterséges intelligenciáról szóló (EU) 2024/1689 rendeletről: kötelezettségek, tilalmak, határidők, fogalmak, bírságok.")
	for message in chat.messages:
		if isinstance(message, Question):
			with st.chat_message("user"):
				st.markdown(message.text)
		else:
			with st.chat_message("assistant"):
				if message.done:
					show_turn(message)
				else:
					pending(message)

	with st.bottom:  # the pinned area: the input, then the disclaimer under it
		question = st.chat_input("Kérdezz az AI Actről…", disabled=chat.busy)
		st.caption(DISCLAIMER)
	if st.session_state.pop("focus_input", False):  # an answer has just finished
		st.html(FOCUS_INPUT, unsafe_allow_javascript=True)
	if question:
		chat.ask(str(question))
		st.rerun()


main()
