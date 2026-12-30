/* Общие кнопки главной и страниц сериалов: «Поделиться», «В календарь», «Где смотреть», установка на телефон */
{
const toast=t=>{const d=document.createElement('div');d.textContent=t;d.setAttribute('role','status');
  d.style.cssText='position:fixed;left:50%;bottom:24px;transform:translateX(-50%);background:var(--ink);color:var(--bg);padding:12px 18px;border-radius:12px;font-weight:700;z-index:50;max-width:90vw';
  document.body.append(d);setTimeout(()=>d.remove(),2500)};
async function share(b){
  const url=new URL(b.dataset.u,document.baseURI).href;
  if(navigator.share){try{await navigator.share({title:b.dataset.share,url});return}catch(e){if(e.name==='AbortError')return}}
  try{await navigator.clipboard.writeText(url);toast('Ссылка скопирована')}catch(e){prompt('Скопируйте ссылку:',url)}
}
function calendar(b){
  const d=document.createElement('dialog');d.setAttribute('aria-label','Добавить в календарь');
  d.style.cssText='border:0;border-radius:16px;padding:18px;width:min(420px,calc(100% - 24px));background:var(--bg);color:var(--ink)';
  const film=b.dataset.film==='1',st='display:block;padding:14px 16px;margin:10px 0;border-radius:12px;background:var(--bg2);color:inherit;text-decoration:none;font-weight:700';
  d.innerHTML=`<h2 style="margin:0 0 6px">В календарь</h2>
<a style="${st}" data-g target="_blank" rel="noopener">Google Календарь<br><small style="font-weight:400">${film?'дата премьеры':'только следующая серия'}</small></a>
<a style="${st}" data-i>Другой календарь<br><small style="font-weight:400">${film?'файл с датой премьеры':'файл со всеми будущими сериями'}, подходит для iPhone</small></a>
<button type="button" style="${st};border:0;width:100%;font:inherit;cursor:pointer">Закрыть</button>`;
  d.querySelector('[data-g]').href=b.dataset.g;d.querySelector('[data-i]').href=b.dataset.cal;
  d.onclick=e=>{if(e.target===d||e.target.closest('a,button'))d.close()};d.onclose=()=>d.remove();
  document.body.append(d);d.showModal();
}
/* «Где смотреть»: поиск по легальным онлайн-кинотеатрам.
   Чтобы потом подключить партнёрские ссылки, достаточно поменять адреса здесь
   (и добавить пометку «Реклама» с erid, как требует закон). */
const WATCH=[
  ['Кинопоиск',q=>'https://www.kinopoisk.ru/index.php?kp_query='+q],
  ['Okko',q=>'https://okko.tv/search/'+q],
  ['Иви',q=>'https://www.ivi.ru/search/?ivi_search='+q],
  ['Кион',q=>'https://kion.ru/search?text='+q],
  ['Wink',q=>'https://wink.ru/search?query='+q],
  ['Start',q=>'https://start.ru/search?q='+q],
];
function watch(b){
  const q=encodeURIComponent(b.dataset.watch),kp=b.dataset.kp;
  const d=document.createElement('dialog');d.setAttribute('aria-label','Где смотреть');
  d.style.cssText='border:0;border-radius:16px;padding:18px;width:min(420px,calc(100% - 24px));background:var(--bg);color:var(--ink)';
  const st='display:flex;justify-content:space-between;align-items:center;padding:14px 16px;margin:8px 0;border-radius:12px;background:var(--bg2);color:inherit;text-decoration:none;font-weight:700';
  const esc=v=>String(v).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  d.innerHTML=`<h2 style="margin:0 0 4px">Где смотреть</h2><p style="margin:0 0 8px;color:var(--mute);font-size:14px">Откроется поиск «${esc(b.dataset.watch)}» в онлайн-кинотеатре. Наличие и озвучка зависят от сервиса.</p>`
    +WATCH.map(([n,f])=>`<a style="${st}" target="_blank" rel="noopener nofollow" href="${esc(n==='Кинопоиск'&&kp?'https://www.kinopoisk.ru/film/'+encodeURIComponent(kp)+'/':f(q))}">${n}<span aria-hidden="true">›</span></a>`).join('')
    +`<button type="button" style="${st};border:0;width:100%;font:inherit;cursor:pointer;justify-content:center">Закрыть</button>`;
  d.onclick=e=>{if(e.target===d||e.target.closest('a,button'))d.close()};d.onclose=()=>d.remove();
  document.body.append(d);d.showModal();
}
document.addEventListener('click',e=>{
  const w=e.target.closest('[data-watch]');if(w)return watch(w);
  const s=e.target.closest('[data-share]');if(s)return share(s);
  const c=e.target.closest('[data-cal]');if(c)calendar(c);
});
/* Кнопка появляется, только если браузер сам предлагает установку */
let ask=null;
addEventListener('beforeinstallprompt',e=>{e.preventDefault();ask=e;const b=document.getElementById('install');if(b)b.hidden=false});
document.getElementById('install')?.addEventListener('click',async e=>{if(!ask)return;e.target.hidden=true;await ask.prompt();ask=null});
}
