"use strict";
const $ = id => document.getElementById(id);
const escapeHTML = val => String(val ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const icons = {
  bag:'<path d="M5 8h14l1 13H4L5 8Z"/><path d="M9 9V6a3 3 0 0 1 6 0v3"/>',
  search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
  arrow:'<path d="M4 12h15m-6-6 6 6-6 6"/>',x:'<path d="m6 6 12 12M18 6 6 18"/>',
  plus:'<path d="M5 12h14M12 5v14"/>',sliders:'<path d="M3 7h9m4 0h5M3 17h3m4 0h11"/><circle cx="14" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>',
  sort:'<path d="M6 4v15l-3-3m3 3 3-3M12 6h9m-9 5h7m-7 5h4"/>',
  grid:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  home:'<path d="M3 11 12 4l9 7M6 10v10h12V10M10 20v-6h4v6"/>',
  tech:'<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8m-4-4v4"/>',
  shirt:'<path d="m8 4-6 4 3 5 3-2v9h8v-9l3 2 3-5-6-4c-2 3-6 3-8 0Z"/>',
  sport:'<path d="m6 5 13 13M4 8l4-4M16 20l4-4M2 6l4-4m12 20 4-4"/>',
  activity:'<path d="M2 12h5l3-8 4 16 3-8h5"/>',box:'<path d="m3 7 9-5 9 5v10l-9 5-9-5V7Zm0 0 9 5 9-5m-9 5v10"/>'
};
const icon = name => '<span class="icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'+icons[name]+'</svg></span>';
document.querySelectorAll("[data-icon]").forEach(el => {el.innerHTML=icon(el.dataset.icon);});
const pesos = new Intl.NumberFormat("es-MX",{style:"currency",currency:"MXN"});
const money = cents => pesos.format(cents/100);
const art = ["SOFA-3P-GRS","CAM-POLO-M","CEL-IPHONE-15","COLCH-YOGA-6MM","PANT-SLIM-32","VEST-DAMA-M","BICI-MNTÑA-26","CAMA-QUEEN-BLN","TV-SAMSUNG-55","TV-LG-65","CEL-SAMSUNG-S24","LAP-DELL-5530"];
const departments = {Todos:["grid"],Hogar:["home","Sala","Recámara"],Moda:["shirt","Caballeros","Damas"],Tecnología:["tech","Smartphones","Televisores","Computadoras"],Deportes:["sport","Deportes","Gym y Fitness"]};
const photo = sku => {
  const i=art.indexOf(sku);
  if(i<0)return '<span aria-hidden="true" class="photo unknown">'+icon("box")+'</span>';
  return '<span aria-hidden="true" class="photo" style="background-image:url(/media/productos.webp);background-position:'+((i%4)*100/3)+'% '+(Math.floor(i/4)*50)+'%"></span>';
};
const state = {products:[], dept:"Todos",min:0,max:Infinity,cart:null,view:"",sequence:0,sku:"",busy:false,ready:false};
const body=$("panel-body"), panel=$("panel");
let noticeTimer, afterLogin;
const accountKey="poolga.cuenta.token";
const getToken=()=>sessionStorage.getItem(accountKey);
const pendingKey="poolga.cuenta.compra";
function updateAccount(){$("account").textContent=getToken()?"Cerrar sesión":"Iniciar sesión";}
function clearAccount(){sessionStorage.removeItem(accountKey);sessionStorage.removeItem(pendingKey);state.cart=null;updateCount();updateAccount();}
async function api(path,{method="GET",data,auth=false}={}) {
  const headers={};
  if(auth){
    if(!getToken())throw new Error("Inicia sesión para continuar.");
    headers.Authorization="Bearer "+getToken();
  }
  if(data!==undefined)headers["Content-Type"]="application/json";
  const controller=new AbortController(), timeout=setTimeout(()=>controller.abort(),12000);
  try{
    const r=await fetch(path,{method,headers,body:data===undefined?undefined:JSON.stringify(data),signal:controller.signal,cache:"no-store"});
    const result=await r.json().catch(()=>null);
    if(!r.ok){
      if(r.status===401&&auth)clearAccount();
      const msg=r.status===401&&auth?"Tu sesión expiró. Inicia sesión de nuevo.":typeof result?.detail==="string"?result.detail:"El servicio no pudo completar la solicitud.";
      throw Object.assign(new Error(msg),{status:r.status});
    }
    if(result===null)throw new Error("La API devolvió una respuesta inesperada.");
    return result;
  }catch(err){if(err.name==="AbortError"||err instanceof TypeError)throw new Error("No se pudo contactar al servicio. Intenta de nuevo.");throw err;}
  finally{clearTimeout(timeout);}
}
function loginView(register=false){
  startView("login",register?"Crear cuenta":"Iniciar sesión");
  body.innerHTML='<form id="credentials" class="form"><label>Usuario<input name="usuario" autocomplete="username" required minlength="3" maxlength="40" pattern="[a-zA-Z0-9_.\\-]+" title="De 3 a 40 letras, números, puntos, guiones o guiones bajos"></label><label>Contraseña<input type="password" name="clave" autocomplete="'+(register?"new-password":"current-password")+'" required minlength="10" maxlength="128"></label><p class="small">Usa al menos 10 caracteres para tu contraseña.</p><button class="primary" value="'+(register?"register":"login")+'">'+(register?"Crear cuenta e iniciar sesión":"Entrar")+'</button></form>'+btn(register?"login":"register",register?"Ya tengo cuenta":"Crear una cuenta","link");
}
function withAccount(work){
  if(getToken())return work();
  afterLogin=work;loginView();
}
async function refreshStock(){
  try{state.stock=await api("/ordenes/inventario");}catch{state.stock=null;}
  render();
}
function stockLabel(sku){
  if(!state.stock)return "Inventario no disponible";
  const n=state.stock[sku]??0;
  return n===0?"Agotado":n===1?"1 unidad disponible":n+" unidades disponibles";
}
function toast(msg){clearTimeout(noticeTimer);$("notice").textContent=msg;$("notice").hidden=false;noticeTimer=setTimeout(()=>{$("notice").hidden=true;},3500);}
function errorMessage(err){
  if(!panel.open){toast(err.message);return;}
  let box=body.querySelector("[role=alert]");if(!box){box=document.createElement("p");box.className="error";box.setAttribute("role","alert");body.prepend(box);}
  box.textContent=err.message;
}
function startView(view,title){
  state.view=view;const seq=++state.sequence;$("panel-title").textContent=title;
  body.innerHTML='<p class="small" role="status">Cargando…</p>';
  if(!panel.open)panel.showModal();panel.scrollTop=0;return seq;
}
function updateCount(){$("count").textContent=Object.values(state.cart?.items||{}).reduce((a,b)=>a+b,0);}
async function refreshCart(){state.cart=await api("/carrito/",{auth:true});updateCount();return state.cart;}
const btn=(action,label,cls="outline",sku="")=>'<button class="'+cls+'" data-action="'+action+'" data-sku="'+escapeHTML(sku)+'">'+label+'</button>';
const bySku=id=>state.products.find(p=>p._id===id);
function render(){
  $("depts").innerHTML=Object.entries(departments).map(([name,[symbol]])=>'<button class="chip" data-dept="'+name+'" aria-pressed="'+(state.dept===name)+'">'+icon(symbol)+name+'</button>').join("");
  $("filter-on").hidden=state.min===0&&state.max===Infinity;
  if(!state.ready)return;
  const norm=s=>s.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLocaleLowerCase("es");
  const q=norm($("search").value.trim());const group=departments[state.dept];
  const items=state.products.filter(p=>(state.dept==="Todos"||group.slice(1).includes(p.categoria))&&p.precio_centavos>=state.min&&p.precio_centavos<=state.max&&norm(p.nombre+" "+p.categoria+" "+p._id).includes(q));
  const rank=p=>art.includes(p._id)?art.indexOf(p._id):art.length;
  const cmp={featured:(a,b)=>rank(a)-rank(b),low:(a,b)=>a.precio_centavos-b.precio_centavos,high:(a,b)=>b.precio_centavos-a.precio_centavos,name:(a,b)=>a.nombre.localeCompare(b.nombre,"es")};
  items.sort(cmp[$("sort").value]);$("results").textContent=items.length+" "+(items.length===1?"producto":"productos");
  $("grid").innerHTML=items.length?items.map(p=>'<article class="card"><button class="tile" aria-label="Ver '+escapeHTML(p.nombre)+'" data-action="detail" data-sku="'+escapeHTML(p._id)+'">'+photo(p._id)+'</button><div class="card-body"><span class="kicker">'+escapeHTML(p.categoria)+'</span>'+btn("detail",escapeHTML(p.nombre),"product-name",p._id)+'<span class="price">'+money(p.precio_centavos)+'</span><span class="stock">'+stockLabel(p._id)+'</span><button class="quick" '+(state.stock&&(state.stock[p._id]??0)===0?"disabled":"")+' data-action="add" data-sku="'+escapeHTML(p._id)+'" aria-label="Agregar '+escapeHTML(p.nombre)+' a la bolsa">'+icon("plus")+'</button></div></article>').join(""):'<div class="empty">Ningún producto coincide. '+btn("reset","Limpiar filtros","link")+'</div>';
}
async function loadProducts(){
  const products=[];for(let n=1;;n++){const batch=await api("/catalogo/productos?pagina="+n);products.push(...batch);if(batch.length<50)break;}
  state.products=products;state.ready=true;render();await refreshStock();
}
async function loadCatalog(){try{await loadProducts();}catch(e){$("results").textContent=e.message;$("grid").innerHTML=btn("reload","Reintentar catálogo");}}
async function detail(sku){
  const seq=startView("detail","Detalle del producto");state.sku=sku;
  try{
    const url="/catalogo/productos/"+encodeURIComponent(sku);
    const [p,reviews]=await Promise.all([api(url),api(url+"/resenas"),refreshStock()]);if(seq!==state.sequence)return;
    body.innerHTML='<div class="panel-product">'+photo(sku)+'</div><span class="kicker">'+escapeHTML(p.categoria)+'</span><h3 class="title">'+escapeHTML(p.nombre)+'</h3><strong class="price">'+money(p.precio_centavos)+'</strong><p class="stock">'+stockLabel(sku)+'</p><p class="small">'+Object.entries(p.atributos).map(([k,v])=>escapeHTML(k.replaceAll("_"," "))+" · "+escapeHTML(v)).join(" / ")+'</p>'+(state.stock&&(state.stock[sku]??0)===0?"":btn("add","Agregar a mi bolsa "+icon("bag"),"primary wide",sku))+'<h3 class="section-title">Reseñas</h3>'+(reviews.length?reviews.map(r=>'<article class="review"><span class="stars" aria-label="'+Number(r.estrellas)+' de 5 estrellas">'+"★".repeat(Number(r.estrellas))+'</span><p>'+escapeHTML(r.texto)+'</p></article>').join(""):'<p class="small">Sé la primera persona en reseñar este producto.</p>')+'<form id="review" class="form"><label>Calificación<select name="estrellas">'+[5,4,3,2,1].map(n=>'<option value="'+n+'">'+n+(n===1?" estrella":" estrellas")+'</option>').join("")+'</select></label><label>Tu reseña<textarea name="texto" required maxlength="1500" rows="2"></textarea></label><button class="outline">Publicar reseña</button></form>';
  }catch(e){if(seq===state.sequence){body.replaceChildren();errorMessage(e);}}
}
function showCart(){
  const cart=state.cart, entries=Object.entries(cart.items), pending=sessionStorage.getItem(pendingKey);
  const rows=entries.map(([sku,qty])=>{
    const p=bySku(sku);return '<div class="line-item">'+photo(sku)+'<div class="grow"><strong>'+escapeHTML(p?.nombre||sku)+'</strong><br><span class="small">'+(p?money(p.precio_centavos):"Precio pendiente")+'</span><br><div class="stepper"><button aria-label="Restar una unidad" data-action="less" data-sku="'+escapeHTML(sku)+'">−</button><span>'+qty+'</span><button aria-label="Sumar una unidad" data-action="add" data-sku="'+escapeHTML(sku)+'">+</button></div></div>'+btn("remove","Quitar","link",sku)+'</div>';
  }).join("");
  const total=entries.every(([sku])=>bySku(sku))?money(entries.reduce((sum,[sku,n])=>sum+n*bySku(sku).precio_centavos,0)):"Por confirmar";
  body.innerHTML=rows+(entries.length?'<div class="between summary"><span>Total estimado</span><b>'+total+'</b></div>':'<p class="empty">Tu bolsa está vacía.</p>')+((entries.length||pending)?btn("checkout",pending||cart.en_compra?"Reintentar confirmación":"Confirmar compra","primary wide"):"");
  if(pending||cart.en_compra)body.querySelectorAll(".stepper button,[data-action=remove]").forEach(b=>b.disabled=true);
}
async function cartView(){const seq=startView("cart","Mi bolsa");try{await refreshCart();if(seq===state.sequence)showCart();}catch(e){if(seq===state.sequence){body.replaceChildren();errorMessage(e);}}}
async function mutate(action,sku){
  if(sessionStorage.getItem(pendingKey))throw new Error("Hay una compra pendiente de confirmar en tu bolsa.");
  const cart=await refreshCart(),current=cart.items[sku]||0;
  const qty=action==="remove"?0:action==="less"?Math.max(0,current-1):current+1;
  state.cart=await api("/carrito/items/"+encodeURIComponent(sku),{method:qty?"PUT":"DELETE",data:qty?{cantidad:qty}:undefined,auth:true});
  updateCount();if(panel.open&&state.view==="cart")showCart();else if(panel.open)await cartView();else toast("Producto agregado a tu bolsa");
}
async function checkout(){
  const version=sessionStorage.getItem(pendingKey)||state.cart.version;
  sessionStorage.setItem(pendingKey,version);
  let receipt;try{receipt=await api("/ordenes/confirmar/"+encodeURIComponent(version),{method:"POST",auth:true});}
  catch(e){if(e.status>=400&&e.status<500){sessionStorage.removeItem(pendingKey);await refreshCart();}if(panel.open&&state.view==="cart")showCart();throw e;}
  sessionStorage.removeItem(pendingKey);startView("receipt","Compra confirmada");
  body.innerHTML='<h3 class="title">Gracias por tu compra.</h3><p class="small order-id">Orden '+escapeHTML(receipt.orden)+'</p>'+btn("history","Ver mis compras","primary wide");
  await Promise.all([refreshCart(),refreshStock()]);
}
async function history(){
  const seq=startView("history","Mis compras");try{const list=await api("/ordenes/historial",{auth:true});if(seq!==state.sequence)return;
    body.innerHTML=list.length?list.map(o=>'<article class="receipt"><span class="subhead">'+escapeHTML(new Date(o.fecha).toLocaleString("es-MX"))+'</span><strong>'+money(o.total_centavos)+'</strong><p class="small order-id">Orden '+escapeHTML(o.id)+'</p>'+o.items.map(i=>'<p>'+i.cantidad+' × '+escapeHTML(bySku(i.sku)?.nombre||i.sku)+' · '+money(i.precio_centavos)+'</p>').join("")+'</article>').join(""):'<p class="empty">Todavía no tienes compras en esta sesión.</p>';
  }catch(e){if(seq===state.sequence){body.replaceChildren();errorMessage(e);}}
}
async function services(){
  const seq=startView("health","Estado de las API");
  const rows=await Promise.all(["catalogo","carrito","ordenes"].map(async(role,i)=>{
    let status="Sin conexión";try{const r=await api("/"+role+"/health");if(r.estado==="ok")status="En línea";}catch(e){status=e.status?"HTTP "+e.status:status;}
    return '<div class="service"><strong>'+["Catálogo","Carrito","Órdenes"][i]+'</strong><span class="'+(status==="En línea"?"good":"bad")+'">'+status+'</span></div>';
  }));if(seq===state.sequence)body.innerHTML=rows.join("")+btn("health","Actualizar","outline wide");
}
function filters(){
  startView("filters","Filtrar por precio");body.innerHTML='<form id="prices" class="form"><label>Desde (MXN)<input type="number" name="min" min="0" step=".01" value="'+(state.min?state.min/100:"")+'"></label><label>Hasta (MXN)<input type="number" name="max" min="0" step=".01" value="'+(isFinite(state.max)?state.max/100:"")+'"></label><button class="primary">Aplicar filtros</button></form>'+btn("reset","Limpiar filtros","link");
}
function reset(){state.dept="Todos";state.min=0;state.max=Infinity;$("search").value="";render();if(panel.open)panel.close();}
function setDept(d){state.dept=d;render();}
async function locked(work,b){
  if(state.busy)return;state.busy=true;if(b)b.disabled=true;
  try{await work();}catch(e){errorMessage(e);}finally{state.busy=false;if(b?.isConnected)b.disabled=false;}
}
document.addEventListener("click",e=>{
  const b=e.target.closest("button");if(!b)return;
  if(b.dataset.dept){setDept(b.dataset.dept);return;}
  const {action,sku}=b.dataset;
  if(action==="register"||action==="login")loginView(action==="register");else if(action==="detail")detail(sku);else if(["add","less","remove"].includes(action))withAccount(()=>locked(()=>mutate(action,sku),b));
  else if(action==="checkout")locked(checkout,b);else if(action==="history")history();else if(action==="reset")reset();
  else if(action==="reload")loadCatalog();else if(action==="health")services();
});
body.addEventListener("submit",e=>{
  e.preventDefault();const f=e.target,v=new FormData(f);
  if(f.id==="credentials"){
    const data={usuario:v.get("usuario").trim(),clave:v.get("clave")};
    const submit=f.querySelector("button");
    if(submit.disabled)return;
    submit.disabled=true;
    (async()=>{
      if(submit.value==="register")await api("/carrito/cuentas",{method:"POST",data});
      const result=await api("/carrito/login",{method:"POST",data});
      sessionStorage.setItem(accountKey,result.token);updateAccount();
      const next=afterLogin;afterLogin=null;panel.close();
      await refreshCart();toast("Sesión iniciada");if(next)await next();
    })().catch(errorMessage).finally(()=>{submit.disabled=false;});
    return;
  }
  if(f.id==="prices"){const min=Math.round(Number(v.get("min"))*100),max=v.get("max")===""?Infinity:Math.round(Number(v.get("max"))*100);if(max<min){errorMessage(new Error("El precio máximo debe ser mayor o igual al mínimo."));return;}state.min=min;state.max=max;panel.close();render();}
  if(f.id==="review"&&!getToken()){withAccount(()=>detail(state.sku));return;}
  if(f.id==="review"){const sku=state.sku,text=String(v.get("texto")).trim();if(!text){errorMessage(new Error("Escribe tu reseña."));return;}locked(async()=>{await api("/catalogo/productos/"+encodeURIComponent(sku)+"/resenas",{method:"POST",auth:true,data:{estrellas:Number(v.get("estrellas")),texto:text}});await detail(sku);},f.querySelector("button"));}
});
$("close").onclick=()=>panel.close();panel.addEventListener("close",()=>{state.sequence++;state.view="";});
$("account").onclick=()=>{
  afterLogin=null;
  if(!getToken()){loginView();return;}
  locked(async()=>{await api("/carrito/sesion",{method:"DELETE",auth:true});clearAccount();toast("Sesión cerrada");},$("account"));
};
$("orders").onclick=()=>withAccount(history);$("bag").onclick=()=>withAccount(cartView);$("health").onclick=services;$("filters").onclick=filters;
$("home-dept").onclick=()=>{setDept("Hogar");$("catalogo").scrollIntoView();};
$("sort").onchange=render;$("search").oninput=render;
updateAccount();render();loadCatalog();if(getToken())refreshCart().catch(e=>toast(e.message));
