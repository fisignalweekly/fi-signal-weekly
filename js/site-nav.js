/* Site header (spec 15 option A). Works without this file: Menu and the dropdowns are native <details>, search submits to /fi/.
   Adds: Escape closes, focus stays in the open phone menu, the page behind it doesn't scroll, one dropdown at a time,
   and a typeahead that loads /fi/search.json only when a search field is focused. */
(function(){
  var hdr=document.querySelector("header.site.sn");if(!hdr)return;
  var root=document.documentElement,menu=hdr.querySelector("details.sitemenu"),dds=[].slice.call(hdr.querySelectorAll("details.dd"));
  var mq=matchMedia("(min-width:600px)");
  function vis(el){return !el.disabled&&!el.closest("[hidden]")&&(el.offsetWidth||el.offsetHeight||el.getClientRects().length)}
  function tabbables(c){return [].filter.call(c.querySelectorAll("summary,a[href],button,input"),vis)}
  function inert(on){[].forEach.call(document.body.children,function(el){
    if(el.contains(hdr)||el.tagName==="SCRIPT")return;on?el.setAttribute("inert",""):el.removeAttribute("inert")})}
  function closeMenu(refocus){if(!menu||!menu.open)return;menu.open=false;if(refocus)menu.querySelector("summary").focus()}
  function closeDds(except,refocus){dds.forEach(function(d){if(d!==except&&d.open){d.open=false;if(refocus)d.querySelector("summary").focus()}})}
  if(menu){
    menu.addEventListener("toggle",function(){root.classList.toggle("sn-lock",menu.open);inert(menu.open)});
    menu.addEventListener("click",function(e){if(e.target.closest(".menu-panel a"))closeMenu(false)});
  }
  dds.forEach(function(d){
    d.addEventListener("toggle",function(){if(d.open)closeDds(d,false)});
    d.addEventListener("focusout",function(){setTimeout(function(){if(d.open&&!d.contains(document.activeElement))d.open=false},0)});
  });
  document.addEventListener("click",function(e){if(!e.target.closest("details.dd"))closeDds(null,false)});
  document.addEventListener("keydown",function(e){
    if(e.key==="Escape"){
      if(menu&&menu.open){e.preventDefault();closeMenu(true);return}
      var o=dds.filter(function(d){return d.open})[0];if(o){e.preventDefault();o.open=false;o.querySelector("summary").focus()}
      return;
    }
    if(e.key!=="Tab"||!menu||!menu.open)return;
    var f=tabbables(menu),i=f.indexOf(document.activeElement);if(!f.length)return;
    if(e.shiftKey&&i<=0){e.preventDefault();f[f.length-1].focus()}
    else if(!e.shiftKey&&(i===f.length-1||i<0)){e.preventDefault();f[0].focus()}
  });
  (mq.addEventListener?mq.addEventListener.bind(mq,"change"):mq.addListener.bind(mq))(function(){if(mq.matches)closeMenu(false);else closeDds(null,false)});
  /* back/forward cache: never come back with a menu open or the page locked, so the restored scroll position holds */
  addEventListener("pageshow",function(ev){if(ev.persisted){closeMenu(false);closeDds(null,false);root.classList.remove("sn-lock");inert(false)}});

  /* typeahead */
  var rows=null,loading=null;
  function load(){
    if(!loading)loading=fetch("/fi/search.json").then(function(r){if(!r.ok)throw r.status;return r.json()}).then(function(d){
      rows=d.rows.map(function(r){return {st:r[0],slug:r[1],name:r[2],city:r[3],cu:r[4],m:r[5],
        nm:r[2].toLowerCase(),hay:(r[2]+" "+r[3]+" "+r[0]+" "+r[7]).toLowerCase()}});return rows}).catch(function(){loading=null;return null});
    return loading;
  }
  function money(m){if(m<0)return "";var b=m/1000;if(b>=1)return "$"+(b>=100?b.toFixed(0):b.toFixed(1)).replace(/\.0$/,"")+"B";return "$"+(m>=10?m.toFixed(0):Math.max(m,0.1).toFixed(1)).replace(/\.0$/,"")+"M"}
  function match(q){
    var toks=q.toLowerCase().split(/\s+/).filter(Boolean),qs=toks.join(" ");
    var res=[];
    for(var i=0;i<rows.length;i++){var r=rows[i],ok=true;
      for(var j=0;j<toks.length;j++)if(r.hay.indexOf(toks[j])<0){ok=false;break}
      if(ok)res.push([r.nm===qs?0:r.nm.indexOf(qs)===0?1:(" "+r.nm).indexOf(" "+qs)>-1?2:3,i,r])}
    res.sort(function(a,b){return a[0]-b[0]||a[1]-b[1]}); /* search.json is largest first */
    return res.map(function(x){return x[2]});
  }
  [].forEach.call(hdr.querySelectorAll("form[data-fi-search]"),function(f){
    var q=f.querySelector("input"),ul=f.querySelector(".ta"),st=f.querySelector(".ta-st"),t;
    function render(){
      var v=q.value.trim();ul.textContent="";
      if(v.length<2){ul.hidden=true;st.textContent="";return}
      if(!rows){st.textContent="Loading…";load().then(function(r){if(r)render();else st.textContent="Search isn't available right now. Press Search to open the directory."});return}
      var res=match(v),top=res.slice(0,4);
      top.forEach(function(r){var li=document.createElement("li"),a=document.createElement("a");a.href="/fi/"+r.st.toLowerCase()+"/"+r.slug+"/";
        var n=document.createElement("span");n.className="nm";n.textContent=r.name;
        var s=document.createElement("span");s.className="sub";s.textContent=[r.city+", "+r.st,r.cu?"Credit union":"Bank",money(r.m)].filter(Boolean).join(" · ");
        a.appendChild(n);a.appendChild(s);li.appendChild(a);ul.appendChild(li)});
      ul.hidden=!top.length;
      st.textContent=!res.length?"No match. Try a shorter name.":res.length>top.length?"Top "+top.length+" of "+res.length.toLocaleString("en-US")+" matches, largest first. Press Search for all.":res.length+(res.length>1?" matches":" match");
    }
    q.addEventListener("focus",load);
    q.addEventListener("input",function(){clearTimeout(t);t=setTimeout(render,90)});
    q.addEventListener("keydown",function(e){if(e.key==="ArrowDown"&&!ul.hidden){var a=ul.querySelector("a");if(a){e.preventDefault();a.focus()}}});
    ul.addEventListener("keydown",function(e){
      var as=[].slice.call(ul.querySelectorAll("a")),i=as.indexOf(document.activeElement);if(i<0)return;
      if(e.key==="ArrowDown"&&i<as.length-1){e.preventDefault();as[i+1].focus()}
      else if(e.key==="ArrowUp"){e.preventDefault();(i?as[i-1]:q).focus()}
    });
    f.addEventListener("submit",function(e){if(!q.value.trim()){e.preventDefault();location.href="/fi/"}});
  });
})();
