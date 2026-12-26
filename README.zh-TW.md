# ez-theater

[English](README.md) | **繁體中文**

把完成的作品或跟 AI 工作的過程，做成一段循環播放的動畫。

這個專案的目的，是把 AI 操作的抽象過程，轉換成視覺化的效果。

這裡是一組 skill，在 [Claude Code](https://code.claude.com/docs) 和 [Codex](https://developers.openai.com/codex) 都能用，每一個都能單獨安裝。你給它一份做好的成品，它給你一個 HTML 檔，點兩下就能播，也可以再錄成影片。

**內容和數字來自你的檔案或 AI 的工作紀錄；誰在動手、先後順序和速度，是演出來的。**

## 看 AI 怎麼把作品做出來

### Excel · 年度損益

![Excel 動畫：游標填入公式，逐步完成年度報表](docs/demos/excel.gif)

### 影片剪輯 · 咖啡廣告

![影片剪輯動畫：游標在時間軸上排列咖啡店的素材和字幕](docs/demos/video.gif)

### 網站製作 · 活動頁

![網站製作動畫：程式碼和瀏覽器預覽隨著每個區塊逐步完成](docs/demos/website.gif)

## 有哪些 skill

| Skill | 你有什麼 | 你會看到什麼 |
|---|---|---|
| `ez-ai-office` | 一段請 AI 做過事的 Claude Code 或 Codex 對話 | 一群像素小人在科技感的工作現場，或貓咪當店長的房子裡，把剛才做的事演一遍 |
| `ez-showtime` | 一份做好的 Excel（`.xlsx`、`.xlsm`） | 一群滑鼠游標在試算表的視窗裡合併資料、整欄運算、畫出圖表 |
| `ez-showtime` | 一支輸出好的影片 | 一群滑鼠游標在剪輯軟體的視窗裡，把它一段一段剪出來 |
| `ez-showtime` | 一個能直接用瀏覽器打開的網頁檔（`.html`） | 一群滑鼠游標在程式編輯器裡寫它，旁邊的預覽一塊一塊長出來 |

Excel、影片、網頁各有**科技風**和**溫暖可愛風**。重播 AI 工作有三種場景：科技感的工作現場、貓咪的共享辦公室、貓店長的客廳。

## 安裝

先裝好 Claude Code 或 Codex、Git 和 Python 3.10 以上。Windows 請在 Git Bash 裡執行下面的指令。

```bash
git clone https://github.com/EasyFrog-Studio/ez-theater.git
cd ez-theater
pip install -r skills/ez-showtime/scripts/requirements.txt
playwright install chromium
```

只想裝 AI 辦公室的話，`pip` 那行改成下面這樣，要裝的東西比較少。`playwright` 那行還是要執行：

```bash
pip install -r skills/ez-ai-office/scripts/requirements.txt
```

再把想要的 skill 整個資料夾複製到你的 skills 資料夾，只要一個就只複製那一個。

用 Claude Code：

```bash
mkdir -p ~/.claude/skills
cp -r skills/ez-ai-office skills/ez-showtime ~/.claude/skills/
```

用 Codex：

```bash
mkdir -p ~/.agents/skills
cp -r skills/ez-ai-office skills/ez-showtime ~/.agents/skills/
```

Windows 也可以用檔案總管複製，位置是 `C:\Users\你的名稱` 裡的 `.claude\skills` 或 `.agents\skills`，沒有就自己建一個。

## 怎麼用

在放檔案的資料夾打開 Claude Code 或 Codex，輸入 skill 的名稱。Claude Code 用 `/` 開頭，Codex 用 `$` 開頭：

```text
/ez-ai-office
$ez-ai-office
```

不知道要什麼也沒關係，它會先用白話介紹，手邊沒東西就先放一段範例給你看。

已經知道要什麼，就直接說。用 Codex 時，把下面例子的 `/` 換成 `$`：

```text
/ez-ai-office 把剛剛做的事重播成駭客風
/ez-showtime 幫 月報.xlsx 做一段酷炫的，來源是 訂單.xlsx 和 商品.xlsx
/ez-showtime 廣告片.mp4 做成可愛風，CapCut 草稿在 廣告片草稿 資料夾
/ez-showtime 把 旅行.mp4 做成酷炫的，素材在 clips 資料夾，配樂是 music.mp3，字幕是 旅行.srt
/ez-showtime 把 index.html 做成動畫，再錄成影片
```

也可以先請 AI 分析 Excel 檔，再用做好的試算表製作動畫。等第一步存檔後，再送出第二步，有原始資料也可以一起給。如果它說公式沒有計算結果，用 Excel 打開檔案存一次，再試就好。

```text
請分析 Excel 檔「銷售.xlsx」，在同一張工作表保留銷售明細、加入每月銷售總額與圖表，存成「銷售分析.xlsx」。
/ez-showtime 把 銷售分析.xlsx 做成動畫，來源是 銷售.xlsx
```

成品會放在你目前資料夾的 `ez-theater-output/`。點兩下打開，按 F11 全螢幕。

## 哪些是真的，哪些是演的

| | 真的 | 演的 |
|---|---|---|
| 重播 AI 工作 | 次數、行數、時間、成功和失敗 | 小人的動作、大螢幕上的示意圖 |
| Excel | 讀到的數值、公式、顏色、圖表，還有對得上的來源欄位 | 滑鼠游標、先後順序、速度 |
| 影片 | 畫面、長度、字幕、音量；剪接點來自草稿，沒有草稿就從畫面判斷 | 滑鼠游標、先後順序、速度 |
| 網頁 | 區塊、程式碼、樣式規則、每一步的預覽畫面、手機版 | 滑鼠游標、先後順序、速度 |

## 隱私

- 特效在你的電腦上做，不會另外上傳檔案。唯一的例外是你用 Claude Code，並主動要 `ez-ai-office` 派 OpenAI 的 AI 同事做事：任務內容和它讀到的檔案會經由你電腦上的 Codex CLI 送給 OpenAI，它也能修改目前資料夾裡的檔案。你沒答應，就不會派。你用的 AI 會看你的檔案和做好的畫面，這跟平常用它一樣。網頁特效會用瀏覽器打開你的網頁，網頁裡的程式會照常執行，也會照常連到網路。Codex 預設不能上網，網頁需要時會先問你。
- 文字裡的姓名、電話、地址、帳號，會依規則自動模糊，但一定有漏網的。**影片和圖片裡的人臉、螢幕、文件都不會自動遮。**
- 重播 AI 工作時，畫面只有固定的詞和數字（會出現 pytest、npm 這類程式名），以及你自己取的名稱，沒有檔名、完整指令或對話。
- **分享之前，自己從頭到尾看一遍。** 要多遮什麼字，或影片的哪幾秒，直接跟它說。

## 已知限制

- 畫面上的字是繁體中文。
- 用 Codex 的情況，測過的是 Windows 上的 0.180 版。更舊的版本留下的對話紀錄可能讀不懂，或只演得出後來的部分。
- Excel 一次演一張工作表。表格太大時只演左上角的部分，列數、欄數這些統計還是整張的。很長的網頁也只演前段。
- 有些內容讀不到或畫不出來，例如由程式產生的網頁原始碼。這時 AI 會告訴你少了什麼。
- CapCut 沒有公開草稿格式。讀不懂，或剪接點跟影片對不上時，它會停下來說原因，AI 再改用影片本身判斷。
- 動畫沒有聲音。
- 影片剪輯特效和錄影片需要 ffmpeg；上面的安裝步驟已經包含一份。限制電腦用量的工具只能在有 NVIDIA 顯示卡的 Windows 上用。

## 資料夾

```text
skills/
├─ ez-ai-office/      重播 AI 工作
└─ ez-showtime/       Excel、影片、網頁
   ├─ SKILL.md        選特效、介紹、交件的流程
   ├─ references/     每種特效的做法
   ├─ scripts/        指令；readers/ 負責讀檔和遮個資
   ├─ assets/         畫面；shared/ 是共用的，其他一種特效一個資料夾
   └─ examples/       假資料，拿來試播
tests/                測試
```

## 改它

```bash
pip install pytest
python -m pytest tests
```

先照上面的步驟裝好 `ez-showtime` 的套件。全部約 1,900 項，會開很多次瀏覽器，要跑一陣子；只改一種特效時，跑它自己的測試檔就好。

限制電腦用量的工具，測試只能在有 NVIDIA 顯示卡的 Windows 上跑。其他電腦請略過它：

```bash
python -m pytest tests --ignore=tests/test_run_capped.py
```

- 每種特效分三段：`scripts/readers/`（重播 AI 工作是 `ez-ai-office` 的 `scripts/office.py`）讀檔 → `*-plan.js` 或 `clock.js` 決定什麼時候做什麼 → 其他檔案負責畫。
- 畫面上任何一刻都只由時間決定，所以可以跳著播，也能逐格錄影。
- 每個 skill 要能單獨安裝，所以兩邊都用到的檔案（`stage.py`、`browser.py`、`look.py`、`video.py`、`run_capped.py`、`page.html`、`references/video.md` 和 `shared/` 裡的三個 JS）各放一份。改了一邊就複製到另一邊，`tests/test_skills.py` 會檢查兩邊一樣。
- 一個頁面的 JS 檔全部合在一起，最外層的名稱不能重複。
- 重播 AI 工作的頁面，只能出現寫死在 `ez-ai-office` 的 `scripts/`、`assets/office/` 裡的詞、數字，和使用者自己取的名稱。新增動作時請守住這條。

## 授權

[MIT](LICENSE) © 2026 Easy老鴿。可以自由使用和修改；散布時，要保留著作權和授權聲明。
