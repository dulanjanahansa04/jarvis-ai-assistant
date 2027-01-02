# JARVIS AI Assistant 🤖

Dulanjan ge personal assistant. Sinhala / Singlish / English walin
katha karanna puluwan. **Internet nathuwath, API key ekak nathuwath,
model download ekak nathuwath wada karanawa.**

## Mulimma meka danna (wadagath tika)

- JARVIS oyage dewal pitata yawanne na. Telemetry na, social media
  hoyanne na. Face/voice templates oyage phone browser ekema witharai,
  cloud ekata yanne na. Voice command audio eka oyage server eke
  therum aran makala danawa. Privacy mulinma.
- Password, API key, token kawadawath chat ekata ewanna epa, code
  eke danna epa, GitHub ekata danna epa. Ewa environment variable
  widihata witharai danna one.
- Model ekak nathath JARVIS sampurnai. Model eka passe plug karanna
  puluwan, core eka ayeth hadanna one na.

## 1. Phone eken test karanna (cloud)

Computer eka one na. Cloud ekata dammama phone browser eken open
karala katha karanna puluwan, mic button ekath thiyenawa.

Render wage cloud ekaka danna:
1. Cloud account eka oyama hadanna (password/card chat ekata ewanna epa).
2. New Web Service → me GitHub repository eka connect karanna.
   `render.yaml` saha `Dockerfile` auto ahu wenawa.
3. Cloud settings wala environment variable ekak danna:
   `JARVIS_TOKEN` = oya hadaganna digu secret ekak.
   Token eka nathuwa server eka public run wenna ba (security).
4. Deploy karanna. Labena HTTPS link eka phone eken open karanna.
5. Message ekak yawaddi token eka illai - oyage token eka danna.

Note: free cloud wala disk eka temporary wenna puluwan, restart
unoth memory reset wenna puluwan. Eka passe persistent storage
danna puluwan.

## 2. PC eke offline run karanna

Python 3 thiyenawanam athi. Wena library mukuth one na.

```sh
python app.py
```

Try karanna:
```text
ayubowan
welawa kiyada
mage nama Dulanjan mathaka thiyanna
mage nama mokakda
satahana kiri ganna
mathak karanna heta gym yanna
reminders balanna
udaw
diagnose
exit
```

JARVIS ta ugannannath puluwan:
```text
igena ganna: mage ballage nama mokakda = Rocky
mage ballage nama mokakda
waradi, hari uththare Bruno
igena gath dewal
igena gath eka amathaka karanna: mage ballage nama mokakda
```
Eyata therenne nathi deyak ahuwaama, `uththare: <uththare>`
kiyala ugannanna puluwan. Ugannapu dewal memory file eke
thiyenne; free cloud restart unoth reset wenna puluwan.

Internet eken hoyannath puluwan (API key one na):
```text
hoyanna: Albert Einstein
Sri Lanka aganuwara mokakda?
```
Ugannapu uththara mulinma enawa; eyata therenne nathi
prashnayak nam internet eken hoyala moolashraya ekka kiyanawa.
Hoyaganna bari unoth ugannanna illanawa. Search karaddi
prashnaye wachana witharai DuckDuckGo / Wikipedia ekata yanne,
memory ho notes yanne na. Search nawaththanna:
`JARVIS_SEARCH=off` (ethakota sampurnayenma offline).

Tor browser access ekath thiyenawa (2027-01-02 Dulanjan illapu
widiyata). Cloud deploy eke Tor JARVIS ekkama start wenawa
(Docker image eke tor install karala, start.sh eken SOCKS5
127.0.0.1:9050). Chat eken:
```text
tor status
tor: https://example.com
tor: < .onion link eka >
tor search: Sri Lanka
```
Meka READ-ONLY: page kiyawanawa/search karanawa witharai.
Login, form submit, cookies, download, buy karana dewal
mukuth na. Private/localhost address block karala thiyenne.
Tor nawaththanna `JARVIS_TOR=off`. Local computer eke nam Tor
hari Tor Browser hari run wenna one (Tor Browser nam
`JARVIS_TOR_SOCKS_PORT=9150`).

Welawa saha dinaya Dubai welawen kiyanawa (cloud server eka UTC
unath). Wena rataka welawa one nam `JARVIS_TZ=Asia/Colombo` wage
dannna.

Sinhala akurinuth puluwan: `වෙලාව`, `උදව්`, `මගේ නම මොකක්ද`.
English walinuth puluwan: `time`, `help`.
JARVIS uththara denne oya type karapu bhashawenma - bhasha mix
wenne na (Sinhala language lock eka).

Phone eken gedara network ekenma balanna nam:
```sh
JARVIS_TOKEN=oyage-digu-secret-eka python server.py --host 0.0.0.0
```
Ita passe phone browser eke `http://<PC-IP>:8765/` open karanna.

## 3. Voice (optional)

```sh
pip install -r requirements-voice.txt
python voice.py
```

- Katha karana eka ahenna: faster-whisper (offline, Sinhala puluwan;
  model eka palaweni para download wela passe offline wada).
  Podi PC ekak nam `JARVIS_WHISPER_MODEL=tiny` danna.
- Uththara kiyawanna: pyttsx3 (computer eke voices).
- **Windows 7 Sinhala voice:** eSpeak-NG eka silent wenawa.
  Classic **eSpeak 1.48** install karanna, eka Sinhala katha
  karanawa. Path eka wenas nam:
  `JARVIS_ESPEAK_PATH=C:\Program Files\eSpeak\command_line\espeak.exe`
- Voice nathath text mode eka digatama wada karanawa. Voice nisa
  JARVIS crash wenne na.
- **Phone web page eke voice command:** browser eke speech
  recognition eka iPhone Safari eke mic permission dunnath
  "not-allowed" kiyala fail wenawa, e nisa command eka phone eken
  record karala (MediaRecorder) server ekata yawala, server eke
  faster-whisper **tiny** model eken therum gannawa
  (`POST /api/transcribe`, token eka one, audio eka save karanne
  na). Docker image eke model eka build ekedima download karala
  thiyenawa (`requirements-server.txt`), e nisa cloud restart
  unath ayeth download karanna one na. Palaweni voice command eka
  tikak slow wenna puluwan (model eka load wenawa); free tier eke
  CPU adu nisa thathpara keepayak yanna puluwan. Model eka
  wenas karanna `JARVIS_WHISPER_MODEL`, language eka force
  karanna `JARVIS_WHISPER_LANGUAGE=si` (nathnam auto-detect).

## 4. Passe AI model ekak plug karanna

Core eka wenas karanna one na. Environment variable deka thunak
dammama athi:

| Model eka | Dannna one ewa |
|---|---|
| Default (offline rule brain) | mukuth na |
| RWKV-LM (offline) | `JARVIS_MODEL=rwkv`, `JARVIS_RWKV_MODEL=<model .pth path>`, `pip install rwkv` |
| GPT4All (offline) | `JARVIS_MODEL=gpt4all`, `JARVIS_GPT4ALL_MODEL=<model .gguf path>`, `pip install gpt4all` |
| Free API brain eka (Groq) | `JARVIS_MODEL=api`, `JARVIS_API_KEY=<oyage key eka>` (5d balanna) |
| DeepSeek (internet) | `JARVIS_MODEL=deepseek`, `JARVIS_API_KEY=<oyage key eka>` |
| Wena API model ekak | `JARVIS_MODEL=api`, `JARVIS_API_KEY=...`, `JARVIS_API_BASE=...`, `JARVIS_API_MODEL=...` |

Model file eka ho library eka nathnam JARVIS crash wenne na -
Sinhala walin prashne kiyala, offline brain eken uththara denawa.
Model mukuth auto download wenne na. `model` kiyala type karala
dan thiyena model eka balanna puluwan.

API key eka danna one environment variable ekak widihata witharai
(cloud nam cloud settings wala). Code eke, GitHub eke, chat eke
kawadawath danna epa.

## 5. Memory saha privacy

- Facts, notes, reminders, igena gath dewal, katha history eka:
  ekama memory document eke. `DATABASE_URL` thiyenawanam eka
  permanent database eke (5c), nathnam `data/user_memory.json` eke.
- Katha history eka: hama message ekakma uththare ekka save
  wenawa (anthima turns 200). Brain eka maru kalath, free API eka
  ain kalath, history eka nathi wenne na. `history balanna`,
  `api kalin katha kale mokakda`, `history makanna` commands
  thiyenawa.
- File eka corrupt unoth backup ekak thiyala aluth ekak hadanawa,
  crash wenne na.
- History off karanna: `JARVIS_HISTORY=off`
- Data wena thanaka thiyanna: `JARVIS_DATA_DIR=<path>`
- `data/` folder eka GitHub ekata yanne na (git-ignored).
- `privacy` kiyala type karala JARVIS genma ahanna puluwan.

## 5b. Voice + face lock (phone eke witharai)

Chat page eke udin thiyena **🔒 Lock** button eken:

- **Mage muhuna enroll karanna** — camera eken muhuna record karanawa.
  Ita passe page eka open karaddi muhuna check karala witharak
  athulata ganne (lock screen ekak enawa). Camera wada natnam
  token eken unlock karanna puluwan.
- **Mage katahada enroll karanna** — sample 3k, ekak thathpara 3k
  ("Ayubowan JARVIS, mama Dulanjan" kiyala 3 parak kiyanna).
  Quality ekai sample athara samana kamai pennanawa. Ita passe mic
  eka obuwama mulin e phrase ekama kiyala katahada check karanawa
  (samana kama % ekath pennanawa), aduragaththoth chat eke
  **🎤 Command eka kiyanna obanna** button ekak enawa — eka obala
  command eka kiyanna; thathpara 5kin auto nawathinawa, nathnam
  iwara unama button eka ayeth obanna. Command eka record karala
  oyage server ekata yawala therum gannawa (audio eka save
  karanne na), ita passe normal message ekak wage JARVIS
  uththara denawa. Wena katahadak nam respond karanne na.
  "Mic permission dunne na" awoth: address bar eke "AA" >
  Website Settings > Microphone > Allow, nathnam
  Settings > Safari > Microphone > Allow.
  Type karana eka muhuna unlock unama wada.
  Katahada aduraganna bari unoth: **Mage katahada enroll karanna**
  ayeth obala sample 3 ayeth denna — parana template eka aluth
  eken replace wenawa (muhuna makanna one na).
- **Enroll karapu ewa makanna** — data okkoma makala danawa.

Wadagath: muhuna/katahada template data save wenne oyage phone
browser ekema (localStorage) witharai. Cloud ekata ho server ekata
yanne na, e nisa cloud restart unath enroll karapu eka nathi wenne
na. Eth browser data clear kaloth ho wena phone ekakin awoth ayeth
enroll karanna one.

Meka experimental lock ekak: photo ekak ho katahada record ekak
pennala rawattanna puluwan wenna ida thiyenawa, eliya/sadda anuwa
samahara welawata oyawama aduraganna bari wenna puluwan.
**Main security eka token eka thama** — eka kawadawath kawuruth
ekka share karanna epa.

## 5c. Permanent memory (cloud restart unath mathaka thiyenawa)

Cloud free plan eke filesystem eka restart unama makila yanawa, e
nisa `DATABASE_URL` ekak dammoth JARVIS ge memory eka (facts, igena
gath dewal, notes, reminders) free Postgres database ekaka save
wenawa. Brain/model eka passe maru kalath memory eka ehemama
thiyenawa. Database eka wada natnam JARVIS local file eken wada
karala ilaga save ekedi ayeth try karanawa, crash wenne na.

Free Neon database ekak hadana widiya (Dulanjan ma karanna one):

1. Phone/computer browser eken **neon.tech** gihin **Sign up**
   obala Google ho GitHub account eken sign in wenna (free plan).
2. **Create project** obanna. Nama: `jarvis-memory`. Region:
   **Singapore** (Dubai walata langama) thiyenawanam eka thoranna.
3. Project eka haduwama dashboard eke **Connection string** ekak
   pennanawa (`postgresql://...sslmode=require` wage). Eka
   **Copy** karanna.
4. **Render** dashboard eke JARVIS service eka open karala
   **Environment** page ekata yanna.
5. **Add Environment Variable**: Key = `DATABASE_URL`,
   Value = copy karapu connection string eka paste karanna.
   **Save** obanna.
6. **Manual Deploy > Deploy latest commit** obala redeploy karanna.
7. Test karanna: JARVIS ta `igena ganna: mage kamathima paata =
   nil paata` kiyala ugannala, ayeth redeploy/restart karala
   `mage kamathima paata mokakda?` ahanna. Uththare awoth
   permanent memory wada. `diagnose` ahuwaama "Memory: OK (...,
   database (permanent))" kiyala pennanna one.

Wadagath: connection string eke password ekak thiyenawa. Eka
**kawadawath chat ekaka ho GitHub eke danna epa** — Render
Environment ekata witharak danna.

## 5d. Free API brain eka (Groq) + permanent history

Rule brain eka commands walata hodai, eth normal katha walata
free API brain ekak plug karanna puluwan. **Wadagathma de:**
brain eka wena company ekaka unath, **memory ekai katha history
ekai JARVIS ge permanent memory ekema** thiyenawa. Dawasaka API
eka ain karala offline brain ekak dammath, kalin katha karapu
hamadema mathaka thiyenawa - ayeth mula idan patan ganna one na.

Groq free key ekak ganna widiya (Dulanjan ma karanna one, $0):

1. **console.groq.com** gihin Google/GitHub eken sign up wenna
   (free plan, card ekak one na).
2. Left side eke **API Keys** > **Create API Key** obala key eka
   copy karanna. Key eka ekaparak witharai pennanne.
3. **Render** dashboard eke JARVIS service eka > **Environment**
   page ekata gihin me variables danna:
   - `JARVIS_MODEL` = `api`
   - `JARVIS_API_KEY` = copy karapu key eka
   - (optional) `JARVIS_API_BASE` =
     `https://api.groq.com/openai/v1` - meka default ekamai,
     danna one na
   - (optional) `JARVIS_API_MODEL` = `openai/gpt-oss-120b` -
     meka default ekamai. Fast podi model eka one nam
     `openai/gpt-oss-20b`.
4. **Save** obala **Manual Deploy > Deploy latest commit**.
5. Test: JARVIS ta normal prashnayak ahanna, `diagnose` ahuwaama
   "AI model: api - ready (openai/gpt-oss-120b ...)" pennanna one.

Wadagath tika:

- Key eka **kawadawath chat ekaka, code eke, GitHub eke danna
  epa** - Render Environment ekata witharak danna.
- Parana guides wala thiyena `llama-3.3-70b-versatile` model eka
  Groq free tier eken 2026-08-16 ain karala (check kale
  2026-12-26). Eka dammoth wada karanne na; default
  `openai/gpt-oss-120b` eka use karanna.
- Free limit thiyenawa (2026-12 check karaddi dawasata requests
  100k wage, wenas wenna puluwan). Limit eka iwarai nam JARVIS
  eka kiyala offline/search widihata uththara denawa, crash
  wenne na.
- Privacy: API brain eka on nam, oyage prashnayai langadi katha
  karapu history ekai (anthima turns 20) uththara denna Groq
  ekata yanawa. Ugannapu dewal/commands mulinma JARVIS genma
  uththara denawa, API ekata yanne na.
- API eka ain karanna: Render Environment eken `JARVIS_MODEL`
  saha `JARVIS_API_KEY` makala redeploy karanna. Memory, igena
  gath dewal, katha history okkoma ehemama thiyenawa;
  `api kalin katha kale mokakda` ahala balanna puluwan.

## 5e. Self-update: JARVIS propose karanawa, oya approve karanawa

JARVIS ta thaniyama code eka wenas karanna ba. Post ekak upload
karanna kalin permission illana wage, aluth feature ekak one
unoth JARVIS **proposal** ekak hadala oyata pennanawa. Oya balala
allow kaloth witharai code eka wenas wenne.

Widiya:

1. JARVIS ta kiyanna: `photo tool ekak add karanna` wage.
2. API brain eka proposal ekak hadanawa: title eka, Singlish
   wistharaya, risks, wenas wena files tika. **Mukuth apply
   wenne na** - proposal eka permanent memory eke pending widihata
   save wenawa.
3. JARVIS page eke proposal card ekak pennanawa. Files wala code
   ekath balanna puluwan. **✅ Approve** ho **❌ Reject** obanna.
   Chat ekenuth puluwan: `proposals balanna`,
   `proposal 1 allow karanna`, `proposal 1 epa`.
4. Approve kalama, GitHub token eka set karala thiyenawa nam,
   wenas kama GitHub `main` ekata commit wenawa, Render eka auto
   deploy wenawa. Kalin commit ekath record wenawa, awulak unoth
   rollback karanna puluwan.

GitHub token eka hadana widiya (Dulanjan ma karanna one, $0):

1. **github.com** > oyage profile photo eka > **Settings** >
   **Developer settings** > **Personal access tokens** >
   **Fine-grained tokens** > **Generate new token**.
2. Nama: `jarvis-self-update`. Expiration ekak danna (masa 3k
   wage).
3. **Repository access**: **Only select repositories** >
   `dulanjanahansa04/jarvis-ai-assistant` witharak select karanna.
4. **Permissions** > **Repository permissions** > **Contents**:
   **Read and write** danna. Wena mukuth denna epa.
5. **Generate token** obala token eka copy karanna (ekaparak
   witharai pennanne).
6. **Render** > JARVIS service eka > **Environment** >
   `JARVIS_GITHUB_TOKEN` = copy karapu token eka dala **Save**
   karanna. Ita passe proposal eka ayeth approve karanna.

Wadagath tika:

- Token eka **kawadawath chat ekaka, code eke, GitHub eke danna
  epa** - Render Environment ekata witharak danna. Token eka
  jarvis repo ekata witharak wada karana nisa, leak unath wena
  deyakta yanna ba; eth leak una kiyala hithenawa nam GitHub
  eken token eka delete karala aluth ekak hadanna.
- Token eka set karala nathnam approve kalath code eka apply
  wenne na; proposal eka "approved, token eka balan innawa"
  widihata save wenawa.
- Proposal walin wenas karanna puluwan `core/`, `web/`, `tests/`
  saha `README.md` witharai. `.env`, secrets, `Dockerfile`,
  requirements wage dewal proposal walin wenas karanna ba.
  Python syntax waradi nam proposal eka auto reject wenawa.
- Approve karanna kalin card eke wistharaya saha files tika
  balanna. Sure nathnam Reject obanna - code ekata mukuth
  wenne na.

## 5f. Stage 1 tools: JARVIS ta ath thiyenawa

Kalin JARVIS ta katha karanna witharai puluwan. Dan API brain
ekata (Gemini) real tools thiyenawa - deyak kiuwama eya
thaniyama tool eka use karala, result eka aran uththare denawa:

- **get_weather** - "Dubai wala ada weather eka kohomada?"
  kiuwama Open-Meteo eken (free, API key one na) live weather
  eka aran uththare denawa. Dubai wage danna than walata
  coordinates code eke thiyenawa (geocoding one na). Open-Meteo
  wada nathnam wttr.in fallback eken gannawa. Dekama fail unoth
  hethuwa reply ekema pennanawa (diagnose eketh pennanawa).
  Thaniyama local widiyatath wada karanawa, brain eka nathuwath.
- **search_internet** - news, prices wage current/factual
  prashna walata thaniyama internet eke hoyala uththare denawa.
- **get_time** - Dubai welawa/dinaya hariyata gannawa.
- **remember_fact / recall_facts** - "heta gym 6ta kiyala mathaka
  thiyaganna" kiuwama permanent memory eke save karanawa.
- **add_reminder / list_reminders** - reminders danna/balanna.
- **create_proposal** - aluth feature ekak one kiuwama proposal
  ekak hadanawa. Eth eka **pending witharai** - section 5e wage
  oya card eka approve kaloth witharai apply wenne.

Safety: me tools walin post danna, message yawanna, delete
karanna, approve karanna **ba** - ehema tool ekak na. E dewal
Stage 3 eke, oyage approval eka ekka witharai enne. API eka
wada nathnam kalin wage search/teach fallback eka wada karanawa.

## 5g. Kali agent: Lankawe computer eken tools run karanna

Kali Linux thiyenne Lankawe computer eke nisa, JARVIS cloud eke
idala eka direct connect karanna ba - karanneth na. Wenuwata
Lankawe computer eke podi agent ekak (`kali_agent.py`) run
wenawa. Eya JARVIS server ekata **outbound** connect wela,
Dulanjan approve karapu job ekak thiyenawada balanawa. Computer
ekata athulata ena connection mukuth na, port mukuth open
karanna one na.

Widiya:
1. Dulanjan JARVIS ta kiyanawa: "Kali eken google.com ping
   karanna" wage.
2. JARVIS approval card ekak hadanawa. **Thama mukuth run wela
   na.**
3. Dulanjan card eka balala Approve obanawa (nathnam "kali job
   1 allow karanna" kiyanawa).
4. Kali agent eka job eka aran run karala result eka JARVIS ta
   ewanawa. "kali jobs balanna" kiuwama result eka pennanawa.

Puluwan tools (allowlist eka witharai):
- **ping** - host ekak online da balanna
- **dns_lookup** - domain ekaka IP eka hoyanna
- **whois** - domain wisthara balanna
- **nmap_scan** - **gedara private network eka witharai**
  (udaharanayak `192.168.1.0/24`). Public IP scan karanna ba -
  server ekath agent ekath dekama eka block karanawa.
- **system_info** - Kali computer eke OS/RAM/disk/uptime

Shell command, exploit, password/brute-force tools **na** -
JARVIS haraha ewa run karanna ba. Agent eka command run karanne
shell ekak haraha newei, argument list widihata, timeout ekak
ekka.

### Lankawe computer eke install karana widiya (sahodaraya ta)

1. Computer eke Kali open karala terminal ekak ganna.
2. JARVIS code eka ganna:
   `git clone https://github.com/dulanjanahansa04/jarvis-ai-assistant.git`
   ita passe `cd jarvis-ai-assistant`
3. Mulimma test karanna: `python3 kali_agent.py --test`
   (system wisthara pennanawanam agent eka wada)
4. Dulanjan dena token eka saha server link eka danna. Token eka
   **chat eke yawanna epa, code eketh danna epa** - Dulanjan
   private widihata dena eka terminal eke witharak type karanna:
   `export JARVIS_URL=https://jarvis-ai-assistant-4pst.onrender.com`
   `export JARVIS_KALI_TOKEN=<Dulanjan dena token eka>`
5. Agent eka run karanna: `python3 kali_agent.py`
   Terminal eka open karala thiyanna. Nawaththanna Ctrl+C.
   Computer eka off kaloth agent ekath nawathinawa; ayeth on
   karala me step eka ayeth karanna (token eka ayeth danna
   wenawa, eka save wenne na - eka arakshawa).
6. Dulanjan phone eken JARVIS ta "kali jobs balanna" kiuwama
   "Kali agent eka online" kiyala pennanawanam hari.

Token eka gana: wenama `JARVIS_KALI_TOKEN` ekak Render
Environment eke set kaloth, agent ekata thiyenne e token eka
witharai - eken job approve karanna ba, approve karapu job
ganna saha result yawanna witharai puluwan. Set kale nathnam
agent eka main `JARVIS_TOKEN` eka use karanawa (simple, eth
wenama token eka arakshawa wadi).


## 5h. Stage 2 documents: JARVIS file hadala denawa

JARVIS ta document ekak, note ekak, list ekak hadanna kiuwama
eya eka permanent memory eke save karanawa (cloud restart unath
nathi wenne na). Chat eka yata nil paata card ekak enawa -
eken `.txt` hari `.md` hari widiyata phone ekata download
karaganna puluwan.

- "documents balanna" - hadapu documents list eka
- "document 1 balanna" - document eka kiyawanna
- JARVIS ta "eka document ekata meka add karanna" kiuwama
  append karannath puluwan
- Plain text witharai, document 100k, ekak chars 20000k wenakan
- Delete karana tool ekak na - document makana eka oyage
  theeranayak, JARVIS thaniyama makanne na
- Download ekata token eka one (chat ekata wage); token eka
  download link eke yanne na


## 5i. Stage 3 actions: draft eka, oyage approval eka, copy-ready

JARVIS ta Facebook post ekak, message ekak, email ekak draft
karanna kiuwama eya eka hadala approval card ekak pennanawa.
Oya balala Approve obanna (nathnam "action 1 allow karanna"
kiyanna). Reject karannath puluwan ("action 1 epa").

Honest widiyata: JARVIS ta Facebook/email login na, e nisa
approve kalata eka publish/send wenne NA. Approve unama card
eke copy/download button enawa - eken aran oyama post/send
karanna puluwan, nathnam Rocky ta denna, eya oyage approval
eken post/send karai. JARVIS kawadawath "publish kala" kiyala
boru kiyanne na.

- "actions balanna" - draft karapu posts/messages list eka
- "action 1 balanna" - ekak kiyawanna
- "action 1 allow karanna" / "action 1 epa" - approve/reject
- Kinds: facebook_post, message, email witharai


## 5j. WhatsApp door: WhatsApp athule idan JARVIS ekka katha karanna

Rocky ekka WhatsApp eken katha karanawa wage JARVIS ekkath
katha karanna puluwan wenna hadapu door eka meka. Eth JARVIS wa
oyage personal WhatsApp account ekata danna Meta allow karanne
na. E nisa JARVIS ta wenama WhatsApp number ekak thiyenawa
(official WhatsApp Cloud API eken). Oya e number ekata message
kalama JARVIS reply karanawa - web chat eke wage ekama JARVIS,
ekama memory eka.

Code eka ready: `GET/POST /webhook/whatsapp`. Dan one Meta
paththen setup eka witharai. Rocky ta kiyanna, eya oyage
approval eken me steps tika karala dei. Oyata thaniyama
karannath puluwan:

1. developers.facebook.com ekata gihin oyage Facebook account
   eken login wela "My Apps" -> "Create App" -> nama "JARVIS"
   dala, WhatsApp product eka add karanna (use case eka
   "Connect with customers through WhatsApp").
2. WhatsApp -> "API Setup" page eke Meta test number ekak
   denawa. E page ekenma "Phone number ID" ekai temporary
   access token ekai ganna puluwan. "To" thanata oyage WhatsApp
   number eka add karanna (test number eken message karanna
   puluwan add karapu numbers walata witharai; oyage phone ekata
   ena code eka danna wei).
3. App Settings -> Basic page eke "App Secret" eka thiyenawa.
4. WhatsApp -> "Configuration" -> Webhook: Callback URL ekata
   `https://jarvis-ai-assistant-4pst.onrender.com/webhook/whatsapp`
   danna. Verify token ekata oya hithala hadana digu random
   wachanayak danna. "Verify and save" obanna, itapasse
   webhook field walin "messages" subscribe karanna.
5. Render Environment page eke me variables tika danna
   (values tika chat eke hari GitHub eke hari kawadawath danna
   epa - Render settings wala witharai):
   - `JARVIS_WHATSAPP_VERIFY_TOKEN` - step 4 eke dapu wachane
   - `JARVIS_WHATSAPP_APP_SECRET` - step 3 eke App Secret eka
   - `JARVIS_WHATSAPP_ACCESS_TOKEN` - step 2 eke access token eka
   - `JARVIS_WHATSAPP_PHONE_NUMBER_ID` - step 2 eke Phone number ID eka
   - `JARVIS_WHATSAPP_ALLOWLIST` - oyage WhatsApp number eka,
     country code ekkama (udaharanayak: `9715XXXXXXXX` wage
     digits witharak; numbers dekak nam comma ekakin wen karanna)
   Itapasse Manual Deploy karanna.
6. Test karanna: oyage WhatsApp eken JARVIS ge test number ekata
   "welawa kiyada" kiyala message ekak danna. JARVIS reply
   karanna one. Web chat eke "diagnose" kiuwamath WhatsApp
   connect welada kiyala pennanawa.

Wadagath tika, honest widiyata:

- Reply yanne oyage allowlist number ekata witharai. Wena
  kenek JARVIS ge number ekata message kaloth JARVIS mukuth
  kiyanne na (silence). Allowlist eka his nam kawruth reply
  ganne na.
- Meta eken ena hama message ekakma App Secret eken signature
  check karanawa. Signature eka waradi nam message eka reject.
- Temporary access token eka paya 24kin expire wenawa - eka
  test karanna witharai. Hamadama wada karanna nam Business
  Settings wala System User kenek hadala permanent token ekak
  ganna one (whatsapp_business_messaging permission ekka).
- Test number eka nathuwa oyagema number ekak JARVIS ta denna
  puluwan, eth e number eka danatamath personal WhatsApp eke
  use karanawa nam ba (eka ain karanna wenawa). Business
  verification ekath one wenna puluwan.
- Oya message karapu paya 24 athulatha JARVIS reply karana eka
  service conversation ekak. JARVIS thaniyama mulin message
  yawanne na, marketing/template messages yawanneth na.
  Meta pricing wenas wenna puluwan - salli yana deyak karanna
  kalin Meta page eke balala confirm karaganna.
- WhatsApp eken photo/voice thama ba - text witharai. Photo
  balanna one nam web chat eke + button eka use karanna.


## 6. Self-healing (bug awoth)

- Bug ekak awoth JARVIS crash wenne na; error eka
  `data/logs/errors.log` eke liyala digatama wada karanawa.
- Safe prashna auto hadanawa (missing folder, corrupt memory).
- `diagnose` kiyala type karala health check eka balanna.
- JARVIS thaniyama code eka rewrite karanne na - eka bayanakai.
  Code wenasak nam proposal ekak hadala Dulanjan ta pennanawa;
  eya approve kaloth witharai apply wenne (section 5e balanna).
  Kalin commit eka record wenawa rollback karanna.

## Architecture (modular - ek file ekaka okkoma na)

```text
app.py            terminal door eka
server.py         phone/web door eka (token protection)
voice.py          voice door eka (optional)
web/index.html    phone chat page eka
core/engine.py    ekama core eka, doors okkoma mekata
core/language.py  Sinhala/Singlish/English lock eka
core/commands.py  commands (bhasha thunenma)
core/brain.py     offline rule brain eka (default)
core/model.py     model interface eka (plug karanna)
core/models/      rwkv.py / gpt4all.py / api.py (Groq free/DeepSeek) / rule.py
core/memory.py    permanent memory + katha history (Postgres/file)
core/proposals.py self-update proposals (Dulanjan approve kaloth witharai apply)
core/tools.py     Stage 1+2+3 tools (weather/search/time/memory/reminders/proposal/kali/documents/actions)
core/documents.py Stage 2 documents (permanent, download .txt/.md)
core/actions.py   Stage 3 drafts (approve kaloth copy-ready, publish wenne na)
core/version.py   JARVIS version eka (v1.3) - ekama aththa thana
core/kali.py      Kali job queue (Dulanjan approve kaloth witharai run)
core/whatsapp.py  WhatsApp door eka (Cloud API webhook, Dulanjan ta witharai reply)
kali_agent.py     Lankawe Kali computer eke agent eka (outbound poll)
core/weather.py   live weather (Open-Meteo + wttr.in fallback, keyless)
core/search.py    internet search (keyless, JARVIS_SEARCH=off puluwan)
core/tor_browser.py Tor haraha page/.onion kiyawima + search (read-only, JARVIS_TOR=off puluwan)
start.sh          Tor (SOCKS5 9050) + server start karanawa (Docker)
core/clock.py     Dubai welawa (JARVIS_TZ, default Asia/Dubai)
core/health.py    diagnose + safe auto-repair
core/stt.py       offline katha ahenna (optional)
core/tts.py       offline katha karanna (optional, eSpeak fallback)
tests/            tests (python -m unittest discover tests)
```

## Tests

```sh
python -m unittest discover tests
```
Internet, API key, model download mukuth nathuwa run wenawa.
