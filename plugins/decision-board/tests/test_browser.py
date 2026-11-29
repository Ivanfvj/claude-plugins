"""Browser check: in headless Chrome, only what the human did is saved, and nothing looks saved when it isn't.

  python3 plugins/decision-board/tests/test_browser.py     (CHROME=<path> to pick the browser)
"""
import html, json, os, re, shutil, socket, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
from urllib.parse import quote

ASSETS = Path(__file__).resolve().parents[1] / "skills/decision-board/assets"
CHROME = os.environ.get("CHROME") or next((c for c in (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", shutil.which("google-chrome") or "",
    shutil.which("chromium") or "") if c and Path(c).exists()), None)

# Runs before the board's own code: ?fail breaks the API, ?slow delays loading answers, ?drafts leaves unsaved text behind.
SETUP = """<script>(function(){
  var real = window.fetch, mode = location.search;
  if (mode === "?fail") window.fetch = (u, o) => /api/.test(u) ? Promise.reject(new TypeError("down")) : real(u, o);
  if (mode === "?slow") window.fetch = (u, o) => /api/.test(u) && !(o && o.method) ? new Promise(r => setTimeout(r, 1800)).then(() => real(u, o)) : real(u, o);
  if (mode === "?drafts") { sessionStorage.setItem("wire-drafts", '{"wire/home-a/hero":"draft"}'); sessionStorage.setItem("wire-unsaved", '{"wire/home-a/hero":"late note"}'); }
})();</script>"""

# Runs inside the page; `check` collects failures, `net` switches POSTs between real, rejected and HTTP 500.
HARNESS = """
(async function(){
  var fails = [], real = window.fetch, wait = ms => new Promise(r => setTimeout(r, ms));
  var $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  var check = (name, got, want) => { if (JSON.stringify(got) !== JSON.stringify(want)) fails.push(name + ": got " + JSON.stringify(got) + ", want " + JSON.stringify(want)); };
  var net = m => { window.fetch = (u, o) => !(o && o.method) || m === "up" ? real(u, o) : m === "down" ? Promise.reject(new TypeError("down")) : Promise.resolve(new Response("{}", { status: 500 })); };
  var api = async p => (await real("/api/" + p)).json();
  var vote = o => real("/api/votes", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(o) });
  var mark = el => el.classList.contains("mk-yes") ? "yes" : el.classList.contains("mk-no") ? "no" : "none";
  var flash = () => $$(".flash").map(x => x.textContent).join("|");
  var type = (el, v, ev) => { el.value = v; el.dispatchEvent(new Event(ev || "input", { bubbles: true })); };
  var click = (el, detail) => el.dispatchEvent(new MouseEvent("click", { bubbles: true, detail: detail }));
  var counts = async () => Object.values(await api("comments")).map(t => t.length);
  await wait(900);
  try { await (async function(){ %s })(); } catch (e) { fails.push("threw " + e.stack); }
  var r = document.createElement("pre"); r.id = "probe"; r.textContent = fails.length ? fails.join("\\n") : "PASS"; document.body.appendChild(r);
})();
"""

CASES = {
    "line marks": ("wire/home-a/", """
        var el = $("main .mk");
        for (var m of ["down", "500"]) {
          net("up"); el.click(); await wait(250); check(m + " saved mark", mark(el), "yes");
          net(m); el.click(); await wait(250); check(m + " goes back", mark(el), "yes"); check(m + " says so", flash(), "Not saved. The board may be offline.");
          el.click(); el.click(); await wait(250); check(m + " fast clicks go back", mark(el), "yes");
          net("up"); el.click(); await wait(250); check(m + " back online", mark(el), "no");
          el.click(); await wait(2600); check("cleared", await api("votes"), {});
        }"""),
    "comments": ("wire/home-a/", """
        $(".mk > .cbtn").click(); type($(".cta"), "keep me");
        window.dispatchEvent(new Event("resize")); check("draft survives a resize", $(".cta").value, "keep me");
        $(".toggle").click(); check("draft survives N", $(".cta").value, "keep me"); $(".toggle").click();
        for (var m of ["down", "500"]) { net(m); $(".csave").click(); await wait(250); check(m + " draft stays", $(".cta").value, "keep me"); }
        net("up"); $(".csave").click(); await wait(250);
        check("saved once", Object.values(await api("comments")).map(t => t.map(c => c.text)), [["keep me"]]);
        for (var m of ["down", "500"]) { net(m); $(".cdel").click(); await wait(250); check(m + " delete keeps it", $$(".cthread .c").length, 1); }
        net("up"); $(".cdel").click(); await wait(250); check("deleted", await api("comments"), {});"""),
    "section votes": ("wire/home-a/", """
        var v = $(".vote"), yes = v.querySelector('[data-v=keep]'), no = v.querySelector('[data-v=cut]'), ta = v.querySelector("textarea"), on = b => b.getAttribute("aria-pressed");
        yes.click(); await wait(250); check("saved", on(yes), "true");
        for (var m of ["down", "500"]) {
          net(m); no.click(); await wait(250); check(m + " goes back", [on(yes), on(no)], ["true", "false"]);
          check(m + " says so", v.querySelector(".saved").textContent, "Not saved");
        }
        net("up"); type(ta, "half-typed"); await wait(1200);
        check("note saved without leaving the box", Object.values(await api("votes")).map(x => [x.verdict, x.note]), [["keep", "half-typed"]]);
        type(ta, "more"); check("no Saved over unsaved text", v.querySelector(".saved").textContent, "");
        type(ta, ""); await wait(1200); yes.click(); await wait(250); check("cleared", await api("votes"), {});"""),
    "mix saves only picks": ("wire/mix/", """
        var key = k => document.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true }));
        var pick = async () => { var v = await api("votes"); return Object.keys(v).map(k => [k, v[k].note]); };
        var slot = i => $$(".slot")[i], id = i => slot(i).dataset.key, btn = i => slot(i).querySelector(".pickbtn"), name = i => slot(i).querySelector(".which").textContent.split(" · ")[0];
        await wait(900); check("opening picks nothing", await pick(), []);
        key("Enter"); key("ArrowRight"); key("ArrowDown"); key("ArrowLeft"); slot(0).querySelector(".which").click(); $(".lang").click(); await wait(900); $(".lang").click(); await wait(300);
        check("browsing picks nothing", await pick(), []);
        var first = name(0); btn(0).click(); await wait(250); var one = await pick();
        check("one pick", one.map(x => [x[0].split("/").pop(), x[1]]), [[id(0), first]]);
        slot(0).querySelector('[data-d="1"]').click(); await wait(250); check("browsing keeps the pick", await pick(), one);
        check("other version is not shown as picked", btn(0).getAttribute("aria-pressed"), "false");
        for (var m of ["down", "500"]) { net(m); btn(0).click(); await wait(250); check(m + " goes back", btn(0).getAttribute("aria-pressed"), "false"); check(m + " says so", /Not saved/.test(flash()), true); }
        check("failed pick is not saved", await pick(), one);
        net("up"); var l = slot(1).querySelector(".mk"); l.click(); await wait(250); check("a click selects its slot", slot(1).classList.contains("focus"), true); l.click(); await wait(250); l.click(); await wait(250);
        await vote({ key: one[0][0].replace(/[^/]+$/, "other"), verdict: null, note: "home-b" });
        btn(0).click(); await wait(250); check("another tab's pick survives", (await pick()).length, 2);
        btn(0).click(); await wait(250); check("picking again clears", (await pick()).map(x => x[1]), ["home-b"]);"""),
    "spanish": ("wire/home-a/", """
        $(".lang").click(); await wait(400); net("down"); $("main .mk").click(); await wait(250);
        check("message", flash(), "No guardado. El tablero puede estar desconectado."); $(".lang").click();"""),
    "answers fail to load": ("wire/home-a/?fail", """
        check("nothing markable", $$(".mk, .vote").length, 0); check("says so", flash(), "Could not load your saved answers. Reload the page before marking.");"""),
    "decide": ("wire/framework/", """
        await wait(400); var o = $(".opt .mk"); o.click(); await wait(250);
        check("pick saved", Object.values(await api("votes")).map(v => [v.verdict, v.page, !!v.question]), [["keep", "framework", true]]);
        net("down"); o.click(); await wait(250); check("goes back", mark(o), "yes"); net("up"); o.click(); await wait(250); o.click(); await wait(250); check("cleared", await api("votes"), {});
        check("no Agree on a question", $$("section[data-q] .vote button").length, 0); check("heading not markable", $$("section[data-q] h3.mk").length, 0);
        check("own key per option", $$(".opt .mk").map(x => x.dataset.lk).filter(k => !k.startsWith("wire/option/r1/")), []);
        type($("section[data-q] .vote textarea"), "both"); await wait(1200);
        check("note names its question", Object.values(await api("votes")).map(v => [v.note, v.question === $("section[data-q]").dataset.q]), [["both", true]]);"""),
    "same option in two questions": ("wire/framework/", """
        await wait(400); var same = $$(".opt .mk").filter(x => x.textContent.indexOf("Neither of these.") === 0); check("two", same.length, 2);
        same[0].click(); await wait(250); check("only one marked", same.map(mark), ["yes", "none"]);"""),
    "rapid saves stay in order": ("wire/home-a/", """
        var n = 0; window.fetch = (u, o) => o && o.method && n++ === 0 ? wait(400).then(() => real(u, o)) : real(u, o);
        var el = $("main .mk"); el.click(); el.click(); await wait(900);
        check("stored is what is shown", [mark(el), Object.values(await api("votes")).map(v => v.verdict)], ["no", ["cut"]]);
        n = 0; var no = $(".vote [data-v=cut]"), yes = $(".vote [data-v=keep]"); yes.click(); no.click(); yes.click(); await wait(900);
        check("section too", [yes.getAttribute("aria-pressed"), (await api("votes"))["wire/home-a/hero"].verdict], ["true", "keep"]);"""),
    "stale tab keeps the note": ("wire/home-a/", """
        await vote({ key: "wire/home-a/hero", note: "from tab 1" });
        $(".vote [data-v=keep]").click(); await wait(250); var e = (await api("votes"))["wire/home-a/hero"]; check("both", [e.verdict, e.note, $(".vote textarea").value], ["keep", "from tab 1", "from tab 1"]);"""),
    "typing is never moved or lost": ("wire/home-a/", """
        $(".mk > .cbtn").click(); type($(".cta"), "hello"); $(".cta").setSelectionRange(2, 2);
        window.dispatchEvent(new Event("resize")); check("caret", [document.activeElement.className, $(".cta").selectionStart], ["cta", 2]);
        var note = $(".vote textarea"); note.focus(); window.dispatchEvent(new Event("resize")); check("focus not stolen", document.activeElement === note, true);
        check("draft kept for a reload", Object.values(JSON.parse(sessionStorage.getItem("wire-drafts"))), ["hello"]);
        net("down"); type(note, "offline note"); await wait(1100); check("note kept for a reload", Object.values(JSON.parse(sessionStorage.getItem("wire-unsaved"))), ["offline note"]);
        net("up"); var sv = $(".csave"); sv.click(); sv.disabled = false; sv.click(); await wait(400); check("one comment", await counts(), [1]);
        click($(".cdel"), 2); await wait(250); check("second click of a double-click deletes nothing", await counts(), [1]);"""),
    "unsaved text comes back after a reload": ("wire/home-a/?drafts", """
        await wait(600); check("comment box reopened", ($(".cta") || {}).value, "draft"); check("note sent", Object.values(await api("votes")).map(v => v.note), ["late note"]);"""),
    "selecting text marks nothing": ("wire/home-a/", """
        var el = $("main .mk"), at = (t, x) => el.dispatchEvent(new MouseEvent(t, { bubbles: true, detail: 1, clientX: x, clientY: 50 }));
        at("mousedown", 10); at("click", 90); await wait(250); check("no mark", await api("votes"), {});
        getSelection().selectAllChildren(el); at("mousedown", 10); at("click", 11); await wait(250); check("a plain click still marks", mark(el), "yes");"""),
    "a double-click never answers its neighbour": ("wire/home-a/", """
        var two = $$("main .mk"); click($(".mk > .cbtn"), 1); click(two[1], 2); click($(".vote button"), 2); await wait(250); check("nothing saved", await api("votes"), {});
        click(two[0], 1); click(two[0], 2); await wait(250); check("double-click on a line is still disagree", mark(two[0]), "no");"""),
    "every comment button can be clicked": ("wire/home-a/", """
        var bad = $$(".mk > .cbtn").filter(b => { b.scrollIntoView({ block: "center" }); var r = b.getBoundingClientRect(), t = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return t !== b; });
        check("covered", bad.map(b => b.parentElement.dataset.src), []);"""),
    "mix keys act on the highlighted section": ("wire/mix/", """
        await wait(900); var b = $$(".pickbtn")[0]; b.focus(); b.click(); await wait(250);
        document.activeElement.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }));
        check("focus follows", [$$(".pickbtn").indexOf(document.activeElement), $$(".slot").indexOf($(".slot.focus"))], [1, 1]);"""),
    "early ES keeps English keys": ("wire/home-a/?slow", """
        $(".lang").click(); await wait(2500); $("main h1").click(); await wait(250);
        check("english", Object.values(await api("votes")).map(v => v.note), ["Never buy the same thing twice."]); $(".lang").click();"""),
    "accented source path": ("wire/framework/source.html?f=" + quote("inputs/reunión.md") + "&l=2&e=2", """
        check("highlighted line", $$(".ln.hl").map(x => x.lastElementChild.textContent), ["Decisión: sí"]);
        check("raw file charset", (await real($("#raw").href)).headers.get("content-type").indexOf("utf-8") > 0, true);"""),
}


def probe(base, board, path, js, profile):
    page = board / path.split("?")[0]
    page = page / "index.html" if page.is_dir() else page
    src = page.read_text()
    page.write_text(src.replace("<head>", "<head>" + SETUP, 1).replace("</body>", "<script>" + HARNESS % js + "</script></body>"))
    out = profile.with_suffix(".html")
    try:
        with out.open("w") as f:
            p = subprocess.Popen([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}", "--window-size=1400,900",
                                  "--timeout=20000", "--virtual-time-budget=20000", "--dump-dom", f"{base}/{path}"], stdout=f, stderr=subprocess.DEVNULL)
            for _ in range(600):   # Chrome can linger after it has printed the page
                if p.poll() is not None or "</html>" in out.read_text():
                    break
                time.sleep(0.1)
            p.kill(); p.wait()
    finally:
        page.write_text(src)
    m = re.search(r'<pre id="probe">(.*?)</pre>', out.read_text(), re.S)
    return html.unescape(m.group(1)) if m else "no result from the page"


def main():
    if not CHROME:
        sys.exit("No Chrome found: set CHROME=<path>")
    tmp = Path(tempfile.mkdtemp())
    board = tmp / "board"
    shutil.copytree(ASSETS / "board", board)
    shutil.copytree(ASSETS / "example", board, dirs_exist_ok=True)
    (board / "inputs/reunión.md").write_text("# Acta\nDecisión: sí\n")
    fw = board / "wire/framework"
    cards = json.loads((fw / "cards.json").read_text())
    cards["cards"][0]["items"][0]["sources"] = ["inputs/reunión.md:2"]
    (fw / "cards.json").write_text(json.dumps(cards))
    decide = json.loads((fw / "decide.json").read_text())
    for q in decide["questions"]:
        q["options"].append("Neither of these.")
    (fw / "decide.json").write_text(json.dumps(decide))
    r = subprocess.run([sys.executable, "wire/tools/sources.py"], cwd=board, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "server.py"], cwd=board, env={**os.environ, "BOARD_PORT": str(port)}, stdout=subprocess.DEVNULL)
    base, bad = f"http://127.0.0.1:{port}", 0
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(base + "/wire/pages.json"); break
            except OSError:
                time.sleep(0.1)
        for i, (name, (path, js)) in enumerate(CASES.items()):
            for f in ("votes.json", "comments.json"):
                (board / f).unlink(missing_ok=True)
            got = probe(base, board, path, js, tmp / f"p{i}")
            print(("ok    " if got == "PASS" else "FAIL  ") + name + ("" if got == "PASS" else "\n  " + got.replace("\n", "\n  ")), flush=True)
            bad += got != "PASS"
    finally:
        srv.terminate(); srv.wait()
        shutil.rmtree(tmp, ignore_errors=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
