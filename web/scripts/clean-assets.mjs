// Delete files in docs/assets that the freshly built index.html no longer references.
import { readFileSync, readdirSync, unlinkSync } from "fs"
const docs = new URL("../../docs/", import.meta.url)
const html = readFileSync(new URL("index.html", docs), "utf8")
const css = readdirSync(new URL("assets/", docs)).filter((f) => f.endsWith(".css")).map((f) => readFileSync(new URL("assets/" + f, docs), "utf8")).join("")
for (const f of readdirSync(new URL("assets/", docs))) {
  if (!html.includes(f) && !css.includes(f)) { unlinkSync(new URL("assets/" + f, docs)); console.log("removed", f) }
}
