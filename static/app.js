const alertBox=document.querySelector('aside')
let timer
function error(text,success=false){
  clearTimeout(timer)
  alertBox.classList.toggle("success",success)
  alertBox.textContent=text
  alertBox.hidden=false
  timer=setTimeout(()=>alertBox.hidden=true,success?2100:5500)
}
const notice=sessionStorage.getItem('notice')
sessionStorage.removeItem('notice')
if(notice)error(notice,true)
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
async function send(el){
  if(el.dataset.pending)return
  const {url,method='POST',next}=el.dataset
  if(method==='DELETE'&&!confirm('Жазбаны жою керек пе?'))return
  const data=el.tagName==='FORM'?new FormData(el):new FormData()
  if(el.dataset.zero)data.set('qty','0')
  el.dataset.pending='1'
  const login=url==='/token'
  if(login){
    data.set('username',data.get('username').trim())
    if(['demo','admin'].includes(data.get('username').toLowerCase())){
      data.set('password',data.get('password').trim())
    }
  }
  try{
    const res=await fetch(url,{method,headers:login?{}:{'Content-Type':'application/json'},
      body:login?new URLSearchParams(data):JSON.stringify(Object.fromEntries(data))})
    if(res.ok){
      const msg={'/token':'Жүйеге кірдіңіз','/logout':'Жүйеден шықтыңыз','/api/register':'Тіркелгі ашылды. Жүйеге кіріңіз.','/api/orders':'Тапсырыс қабылданды'}
      let destination=next||location.href
      if(url==='/api/orders'){
        const result=await res.json().catch(()=>null)
        const orderId=Number(result?.order_id)
        if(Number.isSafeInteger(orderId)&&orderId>0){
          location.assign('/cart?order='+encodeURIComponent(orderId));return
        }
      }
      sessionStorage.setItem('notice',el.dataset.success||msg[url]||(method==='DELETE'||data.get('qty')==='0'?'Жазба жойылды':'Өзгерістер сақталды'))
      location.assign(destination);return
    }
    const {detail}=await res.json()
    if(res.status===401&&!login){sessionStorage.setItem('notice','Қайта кіріңіз');location.assign('/login');return}
    error(typeof detail==='string'?detail:detail[0].msg.split('Value error, ')[1]||'Өрістердің мәні мен ұзындығын тексеріңіз')
  }catch{error('Сервермен байланыс үзілді')}finally{delete el.dataset.pending}
}
document.querySelectorAll('form[data-url]').forEach(f=>f.onsubmit=e=>{e.preventDefault();send(f)})
document.querySelectorAll('button[data-url]').forEach(b=>b.onclick=()=>send(b))
document.querySelectorAll('form:not([data-url])').forEach(f=>f.onformdata=e=>{
  for(const [k,v] of [...e.formData])if(!v)e.formData.delete(k)
})
function scale(values,key){
  const floorSpan={weight:10,bmi:5,pulse:40,high:40,low:40,pressure:60}[key]
  const low=Math.min(...values),high=Math.max(...values)
  const span=Math.max(floorSpan,(high-low)*1.35)
  const stride=[1,2,2.5,5,10,15,20,25,40,50,100,200].find(n=>5*n>=span)||Math.ceil(span/5)
  const min=Math.max(0,Math.round(((low+high)/2-2.5*stride)/stride)*stride)
  return {min,max:min+5*stride,stride}
}
async function chart(){
  const canvas=document.querySelector('canvas'), metric=document.querySelector('#metric')
  if(!canvas)return
  const res=await fetch('/api/readings'+location.search)
  if(!res.ok)return error('График жүктелмеді')
  const rows=(await res.json()).reverse()
  if(!rows.length){canvas.replaceWith('Өлшем табылмады');return}
  const dates=rows.map(r=>Date.parse(r.day))
  const fmt=v=>Number(v.toFixed(1)).toLocaleString('kk-KZ')
  const day=i=>rows[i].day.split('-').reverse().join('.')
  const last=rows.length-1
  let active=last
  function x(i){
    const ratio=last?(dates[i]-dates[0])/(dates[last]-dates[0]):0.5
    return 48+(canvas.clientWidth-78)*ratio
  }
  function draw(){
    const w=canvas.clientWidth,h=canvas.clientHeight,c=canvas.getContext('2d')
    canvas.width=w*2;canvas.height=h*2;c.scale(2,2)
    const key=metric.value
    document.querySelector('#legend').hidden=key!=='pressure'
    const keys=key==='pressure'?['high','low']:[key]
    const values=rows.flatMap(r=>keys.map(k=>r[k]))
    const {min,max,stride}=scale(values,key)
    const y=v=>16+(h-54)*(max-v)/(max-min)
    const unit=metric.selectedOptions[0].textContent.split(', ')[1]
    const colors=['#106dcb','#8c54b2']
    const delta=keys.map(k=>{
      const diff=rows[last][k]-rows[0][k]
      return (diff>0?'+':'')+fmt(diff)
    }).join(' / ')
    document.querySelector('#period').textContent=day(0)+(last?' — '+day(last):'')+' · '+rows.length+' өлшем'
    document.querySelector('#change').textContent=last?'Кезеңдегі өзгеріс: '+delta+' '+unit:'Салыстыру үшін тағы бір өлшем керек'
    document.querySelector('#value').textContent=day(active)+'   ·   '+keys.map((k,i)=>(keys.length===2?(i?'төменгі ':'жоғарғы '):'')+fmt(rows[active][k])).join(' / ')+' '+unit
    document.querySelectorAll('.stat').forEach(b=>b.setAttribute('aria-pressed',b.dataset.key===key))
    c.font='13px Segoe UI';c.fillStyle='#536980'
    for(let i=0;i<=5;i++){
      const v=max-i*stride
      c.fillText(fmt(v),0,y(v)+4)
      c.strokeStyle='#e3ebf2';c.beginPath();c.moveTo(44,y(v));c.lineTo(w-10,y(v));c.stroke()
    }
    c.strokeStyle='#b1c3d7';c.setLineDash([4,5]);c.beginPath()
    c.moveTo(x(active),16);c.lineTo(x(active),h-38);c.stroke();c.setLineDash([])
    c.textAlign='center'
    let prev=-100
    rows.forEach((r,i)=>{
      if(i===last||(x(i)-prev>62&&x(last)-x(i)>62)){
        c.fillText(day(i).slice(0,5),x(i),h-10);prev=x(i)
      }
    })
    keys.forEach((k,j)=>{
      c.beginPath()
      rows.forEach((r,i)=>c.lineTo(x(i),y(r[k])))
      c.strokeStyle=colors[j];c.lineWidth=2.5;c.lineJoin='round';c.stroke()
      rows.forEach((r,i)=>{
        if(last>w/12&&i!==active)return
        c.fillStyle=i===active?colors[j]:'white'
        c.beginPath();c.arc(x(i),y(r[k]),i===active?5:3,0,Math.PI*2);c.fill();c.stroke()
      })
    })
  }
  canvas.onpointermove=canvas.onclick=e=>{
    active=rows.reduce((best,r,i)=>Math.abs(x(i)-e.offsetX)<Math.abs(x(best)-e.offsetX)?i:best,0)
    draw()
  }
  canvas.onkeydown=e=>{
    if(['ArrowLeft','ArrowRight'].includes(e.key)){
      e.preventDefault();active=Math.max(0,Math.min(last,active+(e.key==='ArrowRight'?1:-1)));draw()
    }
  }
  document.querySelectorAll('.stat').forEach(b=>b.onclick=()=>{metric.value=b.dataset.key;draw()})
  metric.onchange=draw;window.onresize=draw;draw()
}
const delivery=document.querySelector('#delivery')
if(delivery){
  const entry=document.querySelector('#entry'),review=document.querySelector('#review')
  const revise=()=>{review.hidden=true;entry.hidden=false;delivery.elements.recipient.focus()}
  document.querySelector('#changeOrder').onclick=revise
  delivery.onsubmit=e=>{
    e.preventDefault()
    if(!review.hidden){send(delivery);return}
    const info=new FormData(delivery)
    const list=review.querySelector('dl')
    list.replaceChildren()
    for(const [id,title] of Object.entries({recipient:'Алушы',phone:'Телефон',city:'Елді мекен',street:'Көше',house:'Үй',apartment:'Пәтер',slot:'Уақыт',note:'Ескерту'})){
      const value=info.get(id).trim()
      if((!['note','apartment'].includes(id)&&!value.length)||
          (['recipient','city','street'].includes(id)&&value.length<2)||
          (id==='phone'&&!/^\+?[0-9]{10,15}$/.test(value.replace(/[ ()-]/g,'')))){
        delivery.elements[id].focus();error(title+' өрісін тексеріңіз');return
      }
      if(value){
        const dt=document.createElement('dt'),dd=document.createElement('dd')
        dt.textContent=title;dd.textContent=id==='slot'?value.replace('-', '–')+' сағ.':value;list.append(dt,dd)
      }
    }
    entry.hidden=true;review.hidden=false;review.querySelector('button').focus()
  }
}
document.querySelectorAll('.view-cart form input').forEach(el=>el.onchange=()=>{
  const dirty=[...document.querySelectorAll('.view-cart form input')].some(i=>i.value!==i.defaultValue)
  document.querySelector('.total a').hidden=dirty
})

document.querySelectorAll('input').forEach(input=>{
  input.oninvalid=()=>{
    if(input.validity.valueMissing)input.setCustomValidity('Осы өрісті толтырыңыз')
    else if(input.validity.patternMismatch)input.setCustomValidity('3–30 таңба: латын әріптері, сандар немесе _')
    else input.setCustomValidity('Мәнді және рұқсат етілген аралықты тексеріңіз')
  }
  input.oninput=()=>input.setCustomValidity('')
})
chart().catch(()=>error('График жүктелмеді'))

document.querySelectorAll('[data-demo]').forEach(button=>{
  button.onclick=()=>{
    const form=button.form
    form.elements.username.value=button.dataset.demo
    form.elements.password.value='Salmaq23!'
    form.querySelectorAll('input').forEach(input=>input.setCustomValidity(''))
    form.requestSubmit()
  }
})
