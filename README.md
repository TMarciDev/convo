# AI Act asszisztens: agentic RAG chatbot

Chatbot az EU mesterséges intelligenciáról szóló rendeletéhez (AI Act, (EU) 2024/1689). Tudásbázisa a rendelet hatályos, konszolidált magyar szövege az EUR-Lexről, és minden állítását a forrásig hivatkozza ("5. cikk (1) bekezdés a) pont"), így a válasz ellenőrizhető a jogszabály szövegén.

- **Python és LangGraph:** egy 6 node-os fő workflow, egy külön RAG algráf és egy LangGraph ingest pipeline.
- **Két eszköz:** jogszabálykeresés (RAG) és determinisztikus bírságkalkulátor.
- **Nyílt modellek:** Gemma 4 LLM és Qwen3-Embedding, helyben Ollamával vagy ingyenes felhős végponton.
- **Docker Compose** indít mindent: Streamlit UI, FastAPI backend MCP szerverrel, Chroma vektoradatbázis, Phoenix tracing.

**Tartalom:** [Kutatás](#kutatás-cikkméretek) · [Telepítés és futtatás](#telepítés-és-futtatás) · [A feladat pontjai](#a-feladat-pontjai) · [Teljesítményteszt](#teljesítményteszt) · [Tervezett fejlesztések](#tervezett-fejlesztések) · [Tesztek](#tesztek-és-terheléses-teszt)

## Kutatás: cikkméretek

A konszolidált AI Act 119 cikkének mérete XLM-RoBERTa tokenben ([`research/article-analysis.ipynb`](research/article-analysis.ipynb)):

<p>
  <img src="research/figures/article-analysis_files/article-analysis_3_0.png" width="49%" alt="A cikkek száma méret szerint, tokenben, az 512-es és 1024-es határral">
  <img src="research/figures/article-analysis_files/article-analysis_5_0.png" width="49%" alt="A 25 leghosszabb cikk, kiemelve a kiugró értékeket (1622 token felett)">
</p>

- Hét kiugró cikk: 3, 5, 57, 60, 75a, 26, 75.
- 512 tokenes határnál a cikkek 50%-a, 1024-nél 18%-a bontandó.
- A beágyazó modell (Qwen3-Embedding) tokenizerével 512-nél 88 cikk bomlik, összesen 462 chunkra.

**Döntés:** strukturális darabolás 512 tokenre ([`src/ingest/chunking.py`](src/ingest/chunking.py)): csak bekezdés, pont és alpont határán vág, és minden chunk megismétli a cikk címét és a felsorolás bevezető mondatát.

## Telepítés és futtatás

Két parancs, a repozitórium gyökeréből, az alábbi beállítások után:

```bash
docker compose up -d --build                   # the app, the vector database and the tracing
docker compose run --rm --build ingest my-run  # fill the knowledge base: download, chunk and embed the act
```

Ezután a chat: http://localhost:8501.

### Ha nincs Docker

Telepítsd a [Docker Desktopot](https://www.docker.com/products/docker-desktop/) (Windows, macOS) vagy a Docker Engine-t Compose-zal (Linux). Minden szolgáltatás konténerben fut, más nem kell hozzá.

### Modellek

**Helyi futtatás:** telepítsd az [Ollamát](https://ollama.com/download), és töltsd le a két modellt:

```bash
ollama pull gemma4:e4b             # LLM, a Gemma 4 laptopon futó változata
ollama pull qwen3-embedding:0.6b   # beágyazó modell, a Qwen3-Embedding legkisebb változata
```

**Felhős futtatás, ingyenes kerettel:**
- LLM: [Gemma 4 31B az OpenRouteren](https://openrouter.ai/google/gemma-4-31b-it:free). Regisztrálj, és hozz létre egy API kulcsot.
- Beágyazás: [Qwen3-Embedding 0.6B a Cloudflare Workers AI-on](https://developers.cloudflare.com/ai/models/%40cf/qwen/qwen3-embedding-0.6b/). Hozz létre egy Workers AI jogosultságú API tokent, és jegyezd fel az Account ID-t.

### Konfiguráció

```bash
# Secrets: LLM_API_KEY (OpenRouter) and EMBEDDING_API_KEY (Cloudflare); for a local Ollama any value works, e.g. "ollama"
cp .env.example .env

# Your own ingest config. The processed act is archived in git (data/runs/structural-512-t/), but the vector
# database is not, and the pipeline never overwrites a run, so build it again under a new name.
# (structural-512-mini-t.yaml holds only 7 articles and builds faster.)
cp experiments/ingest/structural-512-t.yaml experiments/ingest/my-run.yaml
```

- **Ingest** (`experiments/ingest/my-run.yaml`): az `embedding` és az `analysis` szakaszban a `base_url` és a `model` az alábbi táblázat szerint.
- **Kiszolgálás** (`experiments/serving/`): az aktív config nevét az `experiments/active.txt` tartalmazza. OpenRouterrel írd bele, hogy `openrouter`: az [`openrouter.yaml`](experiments/serving/openrouter.yaml)-ben már `run: my-run` és az OpenRouter LLM van. Helyi Ollamával a `baseline.yaml`-ben állítsd be a `run: my-run`-t és az `llm` szakaszt a táblázat szerint.
- **Bírságadatok:** az ingest után ellenőrizd a `data/runs/my-run/toolbox.yaml` minden bejegyzését a 99. és 101. cikkel (a várt értékek: `docs/SPEC.md`, "Tools"), majd állítsd `reviewed: true`-ra. A backend csak az ellenőrzött bejegyzéseket használja.

**A modellnevek szolgáltatónként eltérnek:**

| | Helyi (Ollama) | Felhő |
|---|---|---|
| LLM `base_url` | `http://host.docker.internal:11434/v1` | `https://openrouter.ai/api/v1` |
| LLM `model` | `gemma4:e4b` | `google/gemma-4-31b-it:free` |
| Beágyazás `base_url` | `http://host.docker.internal:11434/v1` | `https://api.cloudflare.com/client/v4/accounts/<ACCOUNT_ID>/ai/v1` |
| Beágyazás `model` | `qwen3-embedding:0.6b` | `@cf/qwen/qwen3-embedding-0.6b` |
| `tokenizer` | `Qwen/Qwen3-Embedding-0.6B` | `Qwen/Qwen3-Embedding-0.6B` |

A teljes AI Act feldolgozása a felhős modellekkel kb. 2 perc: letölti a rendeletet az EUR-Lexről, feldarabolja és beágyazza, az LLM pedig cikkenként tesztkérdéseket és bírságadatokat ír.

### Címek

| Cím | Mi |
|---|---|
| http://localhost:8501 | chat UI (Streamlit) |
| http://localhost:8000/health, `ws://localhost:8000/ws` | backend (FastAPI) |
| http://localhost:8001/mcp | MCP szerver: `search_ai_act`, `calculate_max_fine`, `ask` |
| http://localhost:6006 | Phoenix: minden kérdés és minden ingest run trace-e |
| http://localhost:8010 | Chroma |

### Kísérletezés újraindítás nélkül

A megoldás során fontos szempont volt, hogy a paraméterek a teljes projekt újraindítása nélkül cserélhetők legyenek, az egyszerűbb kísérletezés érdekében. Minden paraméter és minden szöveg, amelyet LLM olvas (promptok, eszközleírások, a strukturált kimenet mezőleírásai), konfigurációs fájlokban van ([`experiments/`](experiments/)), nem a kódban:

- **Kiszolgálási konfiguráció** (`experiments/serving/`: LLM, promptok, top-k, token korlát, a kiszolgált run): a backend minden kérdésnél újraolvassa, így a változás a következő kérdéstől él.
- **Ingest konfiguráció** (`experiments/ingest/`: darabolás, beágyazó modell, kérdésgenerálás): a változás új runt hoz létre saját Chroma kollekciókkal és git archívummal, így a runok egymás mellett megmaradnak és összevethetők.

Ez egészíti ki később a context relevance mérést és az LLM evalt: ugyanaz a kérdéskészlet lefuttatható több konfiguráción, és minden változás a mért számaival együtt a [`docs/EXPERIMENTS.md`](docs/EXPERIMENTS.md)-be kerül.

## A feladat pontjai

![A chat felülete: egy bírságkérdés, a válasz a számítás táblázatával, a 99. cikk hivatkozásával és a lenyitható lépésekkel](demo.png)

### Problémaválasztás és indoklás

- **Miért releváns?** Az AI Act minden szervezetre vonatkozik, amely MI-rendszert fejleszt, forgalmaz vagy használ az EU-ban, és a bírság elérheti a 35 millió eurót vagy a világpiaci árbevétel 7%-át. Kötelezettségei szakaszosan lépnek hatályba (113. cikk), és 2026-ban az (EU) 2026/1744 rendelet módosította, így mindig a hatályos, konszolidált szövegből kell dolgozni.
- **Milyen igényt elégít ki?** Pontos válaszok kötelezettségekről, határidőkről, fogalmakról és bírságokról, pontig menő hivatkozással, amely a jogszabály szövegén ellenőrizhető.
- **Miért nehéz?** A rendelet hosszú (113 cikk, 13 melléklet); egy válaszhoz gyakran több cikk kell (pl. kötelezettség és a hatálybalépés napja); a kérdések hétköznapi szavakat használnak ("arcfelismerés a beléptetéshez"), a rendelet a saját fogalmait ("távoli biometrikus azonosítás"); a bírság képlet, amelyben a cégmérettől függ, hogy a fix felső határ vagy az árbevétel-arányos összeg közül a magasabb vagy az alacsonyabb érvényes, és ezt az LLM-ek gyakran fordítva olvassák.
- **Miért agentic RAG?**
  - A visszakeresés a hatályos szövegre alapozza a választ, amelyet a felhasználó ellenőrizhet.
  - Az ágens eldönti, hogy a kérdés az AI Actről szól-e, és a témán kívüli üzenetre jogi állítás nélkül válaszol.
  - A több cikket érintő kérdést részkérdésekre bontja, és párhuzamosan kutatja.
  - A bírságot determinisztikus kalkulátorral számolja, nem az LLM-mel.
  - Saját hivatkozásait ellenőrzi, és ha nem visszakeresett cikket idéz, újraírja a választ.

### Agentic workflow (LangGraph, legalább 5 node)

Hat node, mindegyik külön fájlban: [`src/backend/graph/`](src/backend/graph/).

```
analyse ──témán kívül──▶ refuse ──▶ END
   │ több részes
   ├──────────────────▶ decompose ──┐
   │ egyszerű                       ▼
   └──────────────────────────▶ research (részkérdésenként, párhuzamosan)
                                    ▼
                                 answer ◀──hibás hivatkozás, újraírás──┐
                                    ▼                                  │
                                 check ────────────────────────────────┘
                                    ▼
                                   END
```

| Node | Feladat | Típus |
|---|---|---|
| `analyse` | Eldönti a beszélgetés fényében, hogy a kérdés az AI Actről szól-e, és több részből áll-e | LLM, strukturált kimenet |
| `refuse` | Válaszol a köszönésre vagy a témán kívüli kérdésre, a rendeletről való állítás nélkül | LLM |
| `decompose` | Legfeljebb 4, egymástól függetlenül megválaszolható részkérdésre bont | LLM, strukturált kimenet |
| `research` | Részkérdésenként, párhuzamosan: az LLM kiválasztja az eszközhívásokat, ezek lefutnak, az eredmény az állapotba kerül | LLM eszközökkel |
| `answer` | A tárolt eredményekből, hivatkozásokkal írja meg a választ, tokenenként streamelve | LLM |
| `check` | Megkeresi a válaszban idézett cikkeket, és ellenőrzi, hogy mind visszakeresett forrásból jön-e; hiba esetén egyszer vissza az `answer`-be, utána figyelmeztetéssel megy ki | Determinisztikus |

- **Autonóm döntéshozatal:** az `analyse` strukturált LLM-kimenete alapján conditional routing három irányba; a `check` visszaküldheti a választ az `answer`-nek.
- **Részfeladatokra bontás és önálló végrehajtás:** a `decompose` részkérdéseire a LangGraph `Send` részkérdésenként egy-egy `research` futást indít, párhuzamosan.
- **Állapotkezelés:** típusos állapot tárolja a kérdést, az előzményeket, az útvonalat, a részkérdéseket, részkérdésenként minden eszközhívást az eredményével, a vázlatot és az ellenőrzés eredményét.
- **Beszélgetés:** egy websocket kapcsolat egy beszélgetés; az `analyse` és az `answer` az utolsó 15 üzenetet látja (legfeljebb 4000 karakter), így a "És ha kkv?" típusú folytatás is működik.

**Miért fix gráf, és nem szabad ReAct ciklus?** Minden node külön tesztelhető és mérhető. A `When the Correct Law Still Fails` cikkben az eszközhasználó ágens rosszabbul teljesített a fix pipeline-nál (recall@1: 15% vs. 23%).

### Eszközök (legalább 2, egy nem visszakeresési)

| Eszköz | Bemenet | Kimenet |
|---|---|---|
| `search_ai_act` | Keresőkifejezés | A visszakeresett cikkek és chunkok hivatkozással és pontszámmal; a RAG algráfot futtatja |
| `calculate_max_fine` | Jogsértési kategória, világpiaci árbevétel (opcionális), cégméret (opcionális) | A maximális bírság, az alkalmazott szabály és a forrás bekezdések; ha az árbevétel vagy a cégméret hiányzik, ezt jelzi, és a válasz rákérdez |

A kalkulátor nem visszakeresés, és az LLM nem számol: csak a bemeneteket választja ki a kérdésből. A bírságszabályokat (felső határ, árbevétel-arány, kkv-szabály) az ingest LLM vonja ki a 99. és 101. cikkből, a kód ellenőrzi, hogy minden szám szerepel a hivatkozott bekezdésben, és ember hagyja jóvá (`reviewed: true`). Az aritmetika kód, amelyet unit tesztek fednek le minden kategóriára és cégméretre.

### RAG algráf

Külön LangGraph algráf ([`src/backend/rag/`](src/backend/rag/)), csak a `search_ai_act` eszközön át hívható, nem számít bele a fő workflow node-jaiba:

1. `embed`: beágyazza a kérdést;
2. `search`: a 8 legközelebbi chunk a Chromából;
3. `assemble`: elhagyja azt a találatot, amelynek szövege egy magasabb rangú találatban már benne van, 3000 tokenre korlátozza a szöveget, és cikkenként csoportosít.

### Adatforrás és feldolgozás

- **Forrás:** a magyar nyelvű, konszolidált AI Act (2026-07-27, CELEX `02024R1689-20260727`, [EUR-Lex](https://eur-lex.europa.eu/legal-content/HU/TXT/?uri=CELEX:02024R1689-20260727)), amelyben a 2026-os módosítások már benne vannak. Tájékoztató jellegű, nem hiteles szöveg; a UI ezt jelzi, és hogy a válasz nem jogi tanács.
- **Ingest pipeline (LangGraph):**
  ```
                                                ┌─ eltérés ──┐
                                                ▼            │
  fetch ──▶ parse ──Send, cikkenként──▶ analyse ──▶ validate ──┐
                         └────────────▶ chunk ──────────────────┤
                                                                ▼
                                                   embed ──▶ archive ──▶ END
  ```
  - Strukturális darabolás (lásd [Kutatás](#kutatás-cikkméretek)); a beágyazott szöveg a rendelet rövid címével, a fejezettel és a szakasszal kezdődik.
  - Cikkenként az LLM tesztkérdéseket ír (fele a rendelet nyelvén, fele hétköznapi szavakkal, a cikk hosszával arányosan) és kivonja a bírságadatokat; a `validate` hiba esetén a hibaüzenettel visszaküldi az LLM-nek javításra.
- **Skálázható integráció:**
  - Bármely konszolidált EUR-Lex jogszabály felvehető a CELEX számával; a GDPR és a DSA szerkezetét is teszteltük.
  - Minden run archiválva van a gitben (`data/runs/<run>/`: chunkok, kérdések, bírságadatok, a használt konfiguráció), és saját Chroma kollekciókat kap, így a verziók nem keverednek.
  - Minden szöveg, amelyet LLM olvas (promptok, eszközleírások, a strukturált kimenet mezőleírásai), a konfigurációs fájlokban van ([`experiments/`](experiments/)). A kiszolgálási konfigurációt a backend minden kérdésnél újraolvassa, így egy prompt- vagy modellcsere újraindítás nélkül él.

### Modellválasztás és trade-offok

| | Fejlesztés (felhő) | Helyi (Ollama) |
|---|---|---|
| LLM | `gemma4:31b` | `gemma4:e4b` |
| Beágyazás | Qwen3-Embedding 0.6B (Cloudflare) | `qwen3-embedding:0.6b` |

- **Nincs fizetős API:** ingyenes felhős végpontok vagy helyi Ollama, mindkét esetben ugyanaz a nyílt modellcsalád. Mindenhol az OpenAI-kompatibilis API-t használjuk, így a váltás egy `base_url` a konfigurációban.
- **Gemma 4:** nyílt súlyú, van felhős és laptopon futó mérete, és a tesztelt felhős modellek közül egyedül adott érvényes strukturált kimenetet az alapértelmezett JSON-schema módszerrel; a `gpt-oss:120b` ebben elbukott, és egy bírságkérdést témán kívülinek ítélt.
- **Trade-off:** a fejlesztő laptop (16 GB RAM, GPU nélkül) a 31B modellt nem futtatja, az `e4b` igen, de gyengébb minőséggel. A 31B eredményei nem vihetők át, ezért mindkettőt értékelni kell.
- **Qwen3-Embedding 0.6B:** többnyelvű, a Cloudflare ingyenes napi kerettel kiszolgálja, és Ollamán is fut, így egy Chroma kollekció mindkét beállítással működik. A lekérdezést mindig a kollekció saját modelljével ágyazzuk be.

### Felhasználói felület (Streamlit)

Csevegés oldalsávval (új chat, chatek listája), tokenenként streamelt markdown válaszokkal és a jogi nyilatkozattal a beviteli mező alatt. Minden válasz alatt a **Lépések** panel mutatja az ágens működését és a RAG eredményét:
- **Útvonal:** a választott ág és a részkérdések;
- **Eszközhívások:** minden hívás bemenettel és kimenettel;
- **Találatok:** a visszakeresett chunkok pontszámmal és hivatkozással;
- **Ellenőrzés:** a hivatkozásellenőrzés eredménye.

### Futtatási környezet

Minden saját szolgáltatásnak saját Dockerfile-ja van (`src/backend`, `src/frontend`, `src/ingest`, `src/eval`), a [`compose.yaml`](compose.yaml) fogja össze őket a Chromával és a Phoenix-szel (rögzített image verziókkal). Az `ingest` és az `eval` igény szerint fut (`docker compose run`).

| Szolgáltatás | Port | Feladat |
|---|---|---|
| `frontend` | 8501 | Streamlit chat |
| `backend` | 8000, 8001 | FastAPI (`/health`, streamelő `/ws`) és az MCP szerver ugyanabban a folyamatban |
| `chroma` | 8010 | vektoradatbázis |
| `phoenix` | 6006 | minden node, LLM- és eszközhívás trace-e |
| `ingest`, `eval` | | igény szerint: run építése, terheléses teszt |

**Unit tesztek** fedik le a fő gráf minden útvonalát, a RAG algráfot, az API-t és az MCP-t, az ingest gráfot, a darabolást, és a bírságkalkulátort minden kategóriára és cégméretre, a két felső határ metszéspontjával együtt.

## Funkcionális értékelés

**Beállítás:** egy 21 magyar kérdésből álló mini értékelő készlet a teljes workflow-n, MCP `ask`-on át, 2026-12-22-én: a terheléses teszt 14 megválaszolt magyar kérdése (`qa-c` 11, `qa-d` 3) és 7 új (`qa-e`) a hiányzó kérdéstípusokra. Kiszolgálási konfiguráció `baseline`, run `structural-512-t`, LLM `gemma4:31b` az Ollama Cloudon. Mindegyik kérdés címkéje a [`data/eval/functional/labels.jsonl`](data/eval/functional/labels.jsonl)-ben: kategória, hogy válaszolnia vagy elutasítania kell-e, a várt cikkek, a bírságkalkulátor várt bemenete, és hogy mit kell tartalmaznia a helyes válasznak (a konszolidált szövegből, mert a webes referenciaválaszok egy része elavult). Elemzés: [`research/functional-eval.ipynb`](research/functional-eval.ipynb); ítéletek: [`data/eval/functional/judge.jsonl`](data/eval/functional/judge.jsonl).

Az ítéletet egy `gemma4:31b` LLM bíró adja ([`experiments/eval/judge.yaml`](experiments/eval/judge.yaml)), a node-okat a címkékhez mérjük. Korlát: ugyanaz a modell bírál, amelyik válaszolt.

**Eredmény:** 21-ből 11 válasz helyes vagy helyesen elutasított, 2 részben helyes, 8 hibás.

<img src="research/figures/functional-eval_files/functional-eval_9_0.png" width="45%" alt="A bíró ítéletei a 21 kérdésre: 7 helyes, 2 részben helyes, 8 hibás, 4 helyesen elutasított">

**Ami sikerült:**
- **Bírság:** mind a 4 kérdés helyes; a kalkulátort mindig a helyes kategóriával, cégmérettel és árbevétellel hívta, más kérdésnél soha.
- **Elutasítás:** a témán kívüli és a rendeletben nem szereplő kérdéseket (4) kitalált tartalom nélkül utasította el.
- **2026-os módosítás és határidők:** helyes szabály és helyes dátum.

**Amiben fejlődni kell:**
- **Hamis elutasítás:** az `analyse` az MI-jártasságról (4. cikk) szóló kérdések közül hármat témán kívülinek vett.
- **Visszakeresés:** a 4. cikket név szerint kérdezve a keresés nem találta meg; a várt cikkek 14-ből csak 8 kérdésnél voltak a találatok között.
- **Túl óvatos válasz:** a hétköznapi megfogalmazású és a pontos hivatkozású kérdésnél a jó cikk megvolt, a válasz mégis elutasítás lett.
- **Hosszú felsorolások:** a részben helyes válaszokból egy-egy pont kimaradt.

## Teljesítményteszt

**Beállítás:** a `data/eval/qa-*.jsonl` mind a 118 kérdése egyszerre, MCP `ask`-on át, 2026-12-21-én. A backend egyszerre legfeljebb 50 kérdést futtat (`RUNS_AT_ONCE`). Kiszolgálási konfiguráció `baseline`, run `structural-512-t`, LLM `gemma4:31b` az Ollama Cloudon, beágyazás a Cloudflare-en. Nyers eredmények: [`data/eval/results/20261221-234549-baseline-gemma4-31b/`](data/eval/results/20261221-234549-baseline-gemma4-31b/latency.md); elemzés: [`research/load-test-analysis.ipynb`](research/load-test-analysis.ipynb).

**Eredmény:** 75 megválaszolt és 43 hibás kérdés (32 kapcsolati hiba és 11 rate limit, HTTP 429, mind az LLM szolgáltatótól). Az utolsó válasz 331 s után érkezett: 13,6 megválaszolt kérdés percenként. Kérdésenként a teljes idő átlaga 269 s (p50 268 s, p95 320 s), ebből átlag 76 s a gráf futása (a backend mérése), és átlag 192 s a gráfon kívül telik el (a kliens ideje mínusz a gráf ideje; lásd a Bottleneck szakaszt). A részletes táblázatok a [`latency.md`](data/eval/results/20261221-234549-baseline-gemma4-31b/latency.md)-ben vannak.

![Minden kérdés az elküldésétől: a gráfon kívüli idő, majd a gráf futása válaszig vagy hibáig; és hogy melyik node-ban történt a 43 hiba](research/figures/load-test-analysis_files/load-test-analysis_4_0.png)

![Átlagos idő node-futásonként LLM-hívásra, eszközhívásra és egyébre bontva; és hová ment el egy kérdés ideje](research/figures/load-test-analysis_files/load-test-analysis_7_0.png)

### Bottleneck

**A gráfon belül a fő bottleneck az LLM végpont áteresztőképessége: a gráf ideje szinte teljesen LLM-idő, és terhelés alatt a szolgáltató lelassul és eldobja a kéréseket. Nem a visszakeresés és nem a saját kódunk. Egy kérdés idejének nagyobbik része (átlag 192 s a 269-ből) viszont a gráfon kívül telik el, és ezt a mostani mérés nem bontja tovább.**

- **A gráf ideje LLM-idő.** A megválaszolt kérdésekben a node-ok idejének 89%-a LLM-hívás, 10%-a eszközhívás, és az eszközidő 95%-a a beágyazó API hívása (`embed`, átlag 2,6 s). A saját kód elhanyagolható: a vektorkeresés 0,1 s, az `assemble` és a hivatkozásellenőrzés 0-ra kerekedik.
- **Terhelés alatt a szolgáltató lelassul.** Az `analyse` csak egy útvonalat ad vissza, mégis ez a leglassabb node (átlag 28,7 s). Minden LLM node p95-e a mediánja többszöröse (`decompose`: p50 4,0 s, p95 78,3 s): ez sorban állás, nem munka.
- **Terhelés alatt a szolgáltató eldobja a kéréseket.** 118-ból 43 kérdés hibázott, mind 429-cel vagy megszakadt kapcsolattal az LLM végponttól, 21 az `analyse`-ban, minden kérdés első LLM-hívásában. Az LLM kliens 3 újrapróbálkozása rövid alapértelmezett várakozással nem volt elég.
- **A gráfon kívüli idő nem a worker szálak sora.** Egy megválaszolt kérdés átlag 218 s-ot töltött a gráfon kívül, és 65 s-ig futott. Ez nem magyarázható az 50 szálas korláttal: minden kérdés legalább 112 s-ot töltött a gráfon kívül, pedig induláskor 50 szál volt szabad, és ha ez az idő mind a gráf előtt telt volna el, egyszerre 91 gráf futott volna, többszöröse a korlátnak. Az idő tehát legalább részben máshol telik el: az MCP és a HTTP rétegben, a 118 egyszerre nyitott kapcsolatnál, vagy a gráf vége és a válasz megérkezése között. **Következő mérés:** időbélyeg a kérés beérkezésekor, a szál indulásakor és a válasz elküldésekor, hogy kiderüljön, hol telik el ez az idő.

### Optimalizálási javaslatok

Javaslatok, még nem mértük őket:

1. **Az egyidejű LLM-hívások korlátozása és újrapróbálkozás backoff-fal.** Az LLM node-ok közös szemaforja (vagy alacsonyabb `RUNS_AT_ONCE`) a szolgáltató által elviselt szintre, és exponenciális backoff a `Retry-After` fejléc figyelembevételével 429-re és kapcsolati hibára. Várható hatás: a 36%-os hibaarány közel nullára esik; a kérdésenkénti késleltetés nagyjából marad, mert a szolgáltató áteresztőképessége a korlát.
2. **Kevesebb LLM-hívás kérdésenként.** Egy megválaszolt kérdés átlag 3,8 LLM node-hívást tesz. Az `analyse` az útvonallal együtt visszaadhatná a részkérdéseket is, így a több részes kérdéseknél (75-ből 17) elmarad a `decompose` hívás; egy szigorúbb `answer` prompt pedig csökkenthetné a hivatkozásellenőrzés utáni újraírásokat (75-ből 18 válasz íródott újra).
3. **Saját kiszolgálás continuous batchinggel.** A Gemma 4 nyílt súlyú, így saját GPU-n futtatható vLLM-mel vagy SGLang-gel, amelyek az egyidejű kéréseket kötegelik ahelyett, hogy rate limitelnék őket. Mindkettő OpenAI-kompatibilis, így a váltás egy `base_url` a kiszolgálási konfigurációban.

## Tervezett fejlesztések

A források a [`docs/ROADMAP.md`](docs/ROADMAP.md) még nyitott feladatai, a [`docs/DECISIONS.md`](docs/DECISIONS.md) tervei és a [`docs/RESEARCH.md`](docs/RESEARCH.md) irodalmi áttekintése. A hivatkozott cikkek a [`docs/papers/`](docs/papers/) mappában vannak.

### Az értékelés befejezése

- **Visszakeresési metrikák** (roadmap 2.3): recall@1, @5, @10, MRR és kontextus tokenek a generált kérdéseken: az ingest LLM cikkenként írt kérdései, mindegyik a saját cikkével címkézve, a nem latin betűs szót tartalmazók nélkül.
- **Nagyobb magyar készlet pontig menő címkével:** a mini készlet bővítése felső határokkal ("legfeljebb", "nem haladhatja meg") és további kérdéstípusokkal. A kérdéstípusok ellenőrzőlistája a `HyPA-RAG, A Hybrid Parameter Adaptive Retrieval-Augmented Generation System for AI Legal and Policy Applications.pdf` kategóriái (egyszerű, összetett, félrevezető, helyzetleíró, összehasonlító, …).
- **Helyi modell:** ugyanez az értékelés `gemma4:e4b`-vel, mert a 31B eredményei nem vihetők át.
- **Az optimalizálási javaslatok mérése** ugyanazzal a terheléses teszttel.

### Okosabb visszakeresés (roadmap 3. fázis)

Mindegyik csak akkor marad, ha a visszakeresési benchmark szerint javít. A tervezett összehasonlítás: fix 512 tokenes ablak, strukturális 512, strukturális 1024, pont szintű index, BM25 és hibrid keresés, a dense sorok Qwen3-Embeddinggel és BGE-M3-mal is.

- **Pontos hivatkozás kikeresése** (`When the Correct Law Still Fails, A Diagnostic Benchmark for Law-in-Force Retrieval in Versioned Legal RAG.pdf`). A rendelkezést megnevező kérdésnél ("Mit mond az 5. cikk (1) bekezdés a) pontja?") a pontot közvetlenül kell kiolvasni a szövegből, nem szemantikus kereséssel: a cikkben a rendelkezést megnevező kérdések recall@10-e 0,97 volt, a többit szinte sosem oldották meg. A mi keresésünk egy ilyen pontot ma nem talál meg.
- **A hétköznapi megfogalmazás átírása** (`StrucChunk, Structure-Aware Retrieval for Legal.pdf`). A cikkben a téves visszakeresések 63%-ánál a kérdés szóhasználata nem egyezett a jogszabályéval. Az `analyse` a keresés előtt a rendelet fogalmaira írhatná át a kérdést.
- **Hibrid keresés: BM25 magyar szótövezéssel, a dense kereséssel RRF-fel összevonva** (`Know When to Fuse, Investigating Non-English Hybrid Retrieval in the Legal Domain.pdf`, `StrucChunk, Structure-Aware Retrieval for Legal.pdf`). Francia jogszabályokon finomhangolás nélkül a fúzió a konfigurációk 82%-ában jobb volt a részeinél; a GDPR-on viszont a dense önmagában nyert. Ezért a mi rendeletünkön kell tesztelni, Snowball magyar szótövezéssel és anélkül.
- **Kis egységekben keresni, egész cikket visszaadni** (`UNLOCKING LEGAL KNOWLEDGE WITH MULTI-LAYERED EMBEDDING-BASED RETRIEVAL.pdf`). A felsorolás elemeiig, a bevezető mondattal együtt indexelve a lényeges visszakeresett chunkok aránya 16,4%-ról 37,9%-ra nőtt. Leginkább a hosszú felsorolásoknál számít, mint a 3. cikk fogalommeghatározásai.
- **Kérdéstípushoz igazított visszakeresés** (`HyPA-RAG, A Hybrid Parameter Adaptive Retrieval-Augmented Generation System for AI Legal and Policy Applications.pdf`). Egy kis osztályozó kérdéstípusonként állította a top-k-t és az átírások számát; a helyesség 0,766-ról 0,814-re nőtt.
- **Fogalommeghatározások keresőtáblaként:** a 3. cikk definíciói fogalom szerint közvetlenül kikereshetők.
- **A generálás tesztelése felső határokon** (`When the Correct Law Still Fails, A Diagnostic Benchmark for Law-in-Force Retrieval in Versioned Legal RAG.pdf`). Helyes szövegrész mellett is a generálási hibák többsége a "legfeljebb" típusú határt fordítva olvasta. A bírságokat a kalkulátor kezeli; a többi határra ("legfeljebb", "nem haladhatja meg") külön teszt kell.
- **Javasolt következő kérdések** a generált kérdések kollekciójából.
- **Nem tervezett:** tudásgráf (a `HyPA-RAG, A Hybrid Parameter Adaptive Retrieval-Augmented Generation System for AI Legal and Policy Applications.pdf` szerint 0,814-ről 0,792-re rontotta a helyességet) és cross-encoder reranker (vegyes eredmények, CPU-n messze a leglassabb lépés, a `Know When to Fuse, Investigating Non-English Hybrid Retrieval in the Legal Domain.pdf` mérése szerint).

### További források (roadmap 4. fázis)

A terv a `docs/DECISIONS.md` 2026-12-21-i bejegyzésében:

- **Mi változott és miért:** az (EU) 2026/1744 módosító rendelet változtatási pontjai és preambulumbekezdései, valamint az eredeti (EU) 2024/1689 rendelet preambulumbekezdései, a visszakeresett cikk kiegészítéseként, nem versengő forrásként. Cikkenként legfeljebb egy változás és egy preambulumbekezdés, cikkszám szerint kikeresve, a token korláton kívül.
- **Csak a konszolidált szöveg marad a szabályok indexe:** ha egy szöveg két verziója egymás mellett van az indexben, a verziót nem ismerő keresés szinte sosem a helyeset adja vissza elsőnek (`When the Correct Law Still Fails, A Diagnostic Benchmark for Law-in-Force Retrieval in Versioned Legal RAG.pdf`).
- **Hazai végrehajtás:** a 2025. évi LXXV. törvény és a nemzeti hatóságok.

## Tesztek és terheléses teszt

```bash
# Unit tests (no network: a fake LLM and a fake embedder)
docker compose run --rm --build --entrypoint python ingest -m unittest discover -s tests/ingest -t .
docker compose run --rm --entrypoint python ingest -m unittest discover -s tests/shared -t .
docker compose run --rm --build backend python -m unittest discover -s tests/backend -t .
docker compose run --rm --build --entrypoint python eval -m unittest discover -s tests/eval -t .

# Load test, with the backend up: every question of data/eval/qa-*.jsonl at once, through MCP
docker compose run --rm --build eval load
docker compose run --rm eval load --sample 10   # an even sample, for a local model
docker compose run --rm eval load --dataset qa-e   # only the named sets, e.g. the new questions of the mini set

# Functional evaluation (in .venv, LLM_API_KEY in .env): node metrics and the judge's verdicts on the mini set
python -m nbconvert --to notebook --execute --inplace research/functional-eval.ipynb

# Download the act only, without building a run
docker compose run --rm --entrypoint python ingest -m ingest.download 02024R1689-20260727 -l HU
```
