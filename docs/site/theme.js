const root=document.documentElement
const isDark=()=>root.dataset.theme?root.dataset.theme==='dark':matchMedia('(prefers-color-scheme: dark)').matches
try{const saved=localStorage.getItem('kagestack-docs-theme');if(saved)root.dataset.theme=saved}catch(error){console.warn(error.name)}
document.getElementById('theme').onclick=()=>{
 root.dataset.theme=isDark()?'light':'dark'
 try{localStorage.setItem('kagestack-docs-theme',root.dataset.theme)}catch(error){console.warn(error.name)}
 dispatchEvent(new Event('themechange'))
}
