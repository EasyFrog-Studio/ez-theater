# Website: build a web page

A whole crew of pointers builds the user's page in a code editor at once. Each is somebody with one job and carries its name: some type markup or rules in different places of the files, others pull the layout into place, carry a colour or a picture to its part, measure, align, check, scroll, save, tick off steps. Several parts are under way at any moment. The live preview shows the page as a browser really renders it with what is written so far, and a small picture of the whole page fills up beside it. The show takes at most 50 seconds.

1. **Find the page**: one finished `.html` file that opens with a double click. Styles, scripts and pictures may lie beside it. A project that needs a server or a build is shown by its built page; when there is none, say so. Done when you hold the path.
2. **Build the show**:

   ```bash
   python "<skill>/scripts/website.py" "<page.html>" --style <tech|cozy>
   ```

   `tech` is 「一個網頁的誕生」, `cozy` 「貓咪的網頁工作室」. The page is opened in a browser, so its scripts run and it may load what it links to from the internet, as when the user opens it. In a sandbox without network, as Codex has by default, a page that links to such things comes out bare, and the command names what it could not read: ask the user to let you run it with network access, and build again. Example: `examples/website/cafe.html`, `launch.html`.
3. **Mind what the page tells.** Phone numbers, accounts, addresses, names after 「我是」 or in a table under 「姓名」, filled-in fields and embedded pages are pixelated by rules; words inside a picture are never seen. Read the page yourself: `--hide "<words>"` covers words wherever they stand, `--show "<words>"` leaves words readable, such as a shop's public phone number once the user agrees.

Then go on with step 4 of SKILL.md.

## What is real

Real: the parts of the page, their source lines, the rules the browser matches to each of them, every state of the preview, the colours and pictures that are carried, the measured sizes and edges, the counts, the phone layout. Acted: the pointers and their jobs, the editor window with its 「Go Live」, and the order and speed of the work. In the first stage of a part only what the page around it hands down is there, such as the body's font. The source is shown in one plain spelling; values such as addresses are left out as 「…」.

A page made by a script has no lines or rules to show: its parts and stages are shown all the same, and the command says on stderr what is missing. Tell the user.
