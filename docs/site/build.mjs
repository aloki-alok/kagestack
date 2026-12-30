import { cpSync, readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'

const [dir, skillsDir, themeFile, out] = process.argv.slice(2)
const here = import.meta.dirname
const read = path => readFileSync(path, 'utf8')

const readme = read(join(dir, 'README.md'))
const files = readdirSync(dir).filter(f => f.endsWith('.md') && f !== 'README.md')
const linked = [...readme.matchAll(/\]\(([a-z0-9-]+)\.md\)/g)].map(m => m[1] + '.md').filter((f, i, a) => files.includes(f) && a.indexOf(f) === i)
const order = [...linked, ...files.filter(f => !linked.includes(f)).sort()]
const titleOf = md => md.match(/^# (.+)$/m)?.[1] ?? ''

function playbookList() {
  return readdirSync(skillsDir).sort().map(name => {
    const md = read(join(skillsDir, name, 'SKILL.md'))
    const description = md.match(/^description: (.+)$/m)?.[1] ?? ''
    const steps = [...md.matchAll(/^\d+\. \*\*(.+?)\*\*/gm)].map((m, i) => `${i + 1}. ${m[1].replace(/[.:]$/, '')}`)
    return `## ${name}\n\n${description}\n\n${steps.join('\n')}\n`
  }).join('\n')
}

const expand = md => md.replace('{{playbooks}}', playbookList)
const pages = [{ id: 'how-kagestack-works', file: 'README.md', title: titleOf(readme), md: readme },
  ...order.map(f => { const md = expand(read(join(dir, f))); return { id: f.slice(0, -3), file: f, title: titleOf(md) || f, md } })]
const data = JSON.stringify({ pages }).replace(/</g, '\\u003c')
const script = read(join(here, 'site.js'))
const style = read(themeFile) + read(join(here, 'site.css'))
const themeScript = read(join(here, 'theme.js'))
const mark = read(join(here, 'mark.svg')).trim()
const themeIcon = read(join(here, 'theme-icon.svg')).trim()
const favicon = 'data:image/svg+xml,' + encodeURIComponent(mark.replace('<rect', '<style>.t{fill:#0a0a0a}.g{fill:#fff}@media (prefers-color-scheme:dark){.t{fill:#f5f5f5}.g{fill:#0a0a0a}}</style><rect'))
const icon = `<link rel="icon" type="image/svg+xml" href="${favicon}">`
const header = (docs, example, search) => `<header><div class="bar">
 <a class="logo" href="${docs}#how-kagestack-works"><span aria-hidden="true">${mark}</span>kagestack</a>
 <nav class="links" aria-label="Site"><a href="${docs}#how-kagestack-works">Docs</a><a href="${docs}#changes">Changes</a><a href="loop.html"${example}>Example</a><a href="https://github.com/aloki-alok/kagestack">GitHub</a></nav>
 <div class="tools">${search}<button class="icon" id="theme" aria-label="Switch between light and dark">${themeIcon}</button></div>
</div></header>`

writeFileSync(out, `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>kagestack docs</title>
${icon}
<meta name="description" content="What kagestack does for coding agents, how it works, and why each change shipped.">
<style>${style}</style></head><body>
<a class="skip" href="#main">Skip to content</a>
${header('', '', '<button id="sbtn">Search</button>')}
<div class="page"><aside><button id="pages" aria-expanded="false" aria-controls="tree">All pages</button><nav id="tree" aria-label="Pages"></nav></aside><main id="main" tabindex="-1"></main></div>
<dialog id="search" aria-label="Search the docs"><input id="q" aria-label="Search the docs" placeholder="Search the docs" autocomplete="off" autofocus><div id="res"></div></dialog>
<script src="https://cdn.jsdelivr.net/npm/marked@12.0.2/marked.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>${themeScript}
const D=${data};
${script}</script></body></html>
`)
const parts = { icon, style, theme: themeScript, header: header('./', ' aria-current="page"', '') }
writeFileSync(join(dirname(out), 'loop.html'), read(join(here, 'loop.html')).replace(/{{(\w+)}}/g, (_, name) => parts[name]))
cpSync(join(here, 'fonts'), join(dirname(out), 'fonts'), { recursive: true })
cpSync(out, join(dirname(out), '404.html'))
console.log('wrote', out, pages.length, 'pages')
