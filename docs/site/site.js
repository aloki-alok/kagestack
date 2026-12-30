const P=D.pages,$=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)]
const esc=s=>s.replace(/&/g,'&amp;').replace(/</g,'&lt;')
const plain=md=>md.replace(/```[\s\S]*?```/g,'').replace(/\[([^\]]+)\]\([^)]+\)/g,'$1').replace(/[#`*]/g,'').replace(/\s+/g,' ').trim()
const slug=s=>s.toLowerCase().replace(/[^a-z0-9]+/g,'-')
const token=n=>getComputedStyle(root).getPropertyValue('--'+n).trim()
let cur=-1,drawn=0
async function draw(){
 const [paper,ink,mid,line,panel]=['paper','ink','mid','line','panel'].map(token)
 mermaid.initialize({startOnLoad:false,theme:'base',securityLevel:'strict',fontFamily:'Geist, system-ui, sans-serif',
  flowchart:{useMaxWidth:false,nodeSpacing:32,rankSpacing:36,padding:14},
  themeVariables:{fontSize:'15px',primaryColor:paper,primaryTextColor:ink,primaryBorderColor:line,lineColor:mid,edgeLabelBackground:panel},
  themeCSS:'.node rect{rx:8;ry:8} .you>rect,.check>rect{stroke:'+ink+'!important}'})
 await document.fonts.ready
 for(const f of $$('figure')){
  f.innerHTML=(await mermaid.render('m'+(drawn++),f.dataset.src)).svg
 }
}
function foldReleases(){
 $$('.prose h2').forEach((h,i)=>{
  const [version,date,...title]=h.textContent.split(' · ')
  const d=document.createElement('details'),s=document.createElement('summary'),b=document.createElement('div'),w=document.createElement('span')
  d.id=slug(h.textContent);d.open=i===0;b.className='body';w.className='when'
  while(h.nextElementSibling&&h.nextElementSibling.tagName!=='H2')b.append(h.nextElementSibling)
  h.before(d)
  if(title.length){h.textContent=title.join(' · ');w.textContent=version+', '+date}
  s.append(h,w);d.append(s,b)
  s.onclick=()=>history.replaceState(null,'','#changes/'+d.id)
 })
}
function show(id){
 cur=Math.max(0,P.findIndex(p=>p.id===id))
 const p=P[cur],prev=P[cur-1],next=P[cur+1]
 const fig=p.md.match(/^```mermaid\n([\s\S]*?)```/)?.[1]
 const body=p.md.replace(/^```mermaid\n[\s\S]*?```\s*/,'').replace(/^# .+\n+/,'')
 const lead=body.match(/^[^#\n].+$/m)?.[0]??''
 const link=md=>md.replace(/\]\(([a-z-]+)\.md(?:#([a-z0-9-]+))?\)/g,(_,page,part)=>'](#'+page+(part?'/'+part:'')+')')
 $('#main').innerHTML='<h1>'+esc(p.title)+'</h1><p class="lead">'+marked.parseInline(link(lead))+'</p>'+(fig?'<figure tabindex="0" role="img" aria-label="Diagram: '+esc(p.title)+'"></figure>':'')
  +'<div class="prose">'+marked.parse(link(body.replace(lead,'')))+'</div><nav class="pager" aria-label="Next and previous page">'
  +(prev?'<a href="#'+prev.id+'"><span>Previous</span>'+esc(prev.title)+'</a>':'')+(next?'<a class="next" href="#'+next.id+'"><span>Next</span>'+esc(next.title)+'</a>':'')+'</nav>'
 if(fig)$('figure').dataset.src=fig
 const folded=p.id==='changes'
 if(folded)foldReleases()
 const heads=folded?[]:$$('.prose h2')
 heads.forEach(h=>{h.id=slug(h.textContent);h.dataset.text=h.textContent;h.insertAdjacentHTML('beforeend','<a class="anchor" aria-label="Link to this section" href="#'+p.id+'/'+h.id+'">#</a>')})
 $('#tree').innerHTML=P.map(q=>'<a href="#'+q.id+'"'+(q===p?' aria-current="page"':'')+'>'+esc(q.title)+'</a>'+(q===p&&heads.length?'<div class="sub">'+heads.map(h=>'<a href="#'+p.id+'/'+h.id+'" data-h="'+h.id+'">'+esc(h.dataset.text)+'</a>').join('')+'</div>':'')).join('')
 $$('.links a').forEach(a=>{if(a.hash==='#'+(folded?'changes':P[0].id))a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')})
 document.title=p.title+' · kagestack'
 spy()
 return draw()
}
const closePages=()=>{$('#tree').classList.remove('open');$('#pages').setAttribute('aria-expanded','false')}
const toTop=()=>scrollTo({top:0,behavior:'instant'})
async function route(){
 closePages()
 const [id,part]=location.hash.slice(1).split('/'),moved=id!==P[cur]?.id
 if(moved){const drawing=show(id);toTop();await drawing}else if(!part)toTop()
 const el=part&&document.getElementById(part)
 if(el){if(el.tagName==='DETAILS')el.open=true;el.scrollIntoView({behavior:moved?'instant':'auto'})}
}
function spy(){
 const on=$$('.prose>h2').filter(h=>h.getBoundingClientRect().top<140).at(-1)?.id
 $$('#tree a[data-h]').forEach(a=>a.classList.toggle('on',a.dataset.h===on))
}
addEventListener('scroll',spy,{passive:true});addEventListener('hashchange',route);addEventListener('themechange',draw)
addEventListener('click',e=>{const a=e.target.closest('a[href^="#"]');if(a&&a.hash===location.hash&&!a.hash.includes('/')){closePages();toTop()}})
$('.skip').onclick=e=>{e.preventDefault();$('#main').focus()}
$('#pages').onclick=()=>$('#pages').setAttribute('aria-expanded',$('#tree').classList.toggle('open'))
const texts=P.map(p=>plain(p.md))
let sel=0
function search(raw){
 const q=raw.trim().toLowerCase(),hits=P.map((p,i)=>({p,text:texts[i],at:texts[i].toLowerCase().indexOf(q)})).filter(x=>x.at>=0)
 sel=0
 $('#res').innerHTML=hits.length?hits.map(({p,text,at},k)=>'<a href="#'+p.id+'"'+(k?'':' class="sel"')+'>'+esc(p.title)+(q?'<small>'+esc(text.slice(Math.max(0,at-50),at))+'<mark>'+esc(text.slice(at,at+q.length))+'</mark>'+esc(text.slice(at+q.length,at+q.length+70))+'</small>':'')+'</a>').join(''):'<p>No page mentions that.</p>'
}
const openSearch=()=>{$('#q').value='';search('');$('#search').showModal()}
$('#sbtn').onclick=openSearch
$('#search').onclick=e=>{if(e.target===$('#search')||e.target.closest('a'))$('#search').close()}
$('#q').oninput=e=>search(e.target.value)
$('#q').onkeydown=e=>{
 const a=$$('#res a'),step={ArrowDown:1,ArrowUp:a.length-1}[e.key]
 if(step&&a.length){e.preventDefault();a[sel].classList.remove('sel');sel=(sel+step)%a.length;a[sel].classList.add('sel');a[sel].scrollIntoView({block:'nearest'})}
 if(e.key==='Enter')a[sel]?.click()
}
addEventListener('keydown',e=>{if(e.key==='/'&&!e.metaKey&&!e.ctrlKey&&!$('#search').open){e.preventDefault();openSearch()}})
route()
