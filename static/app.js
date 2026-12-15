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
      sessionStorage.setItem('notice',msg[url]||(method==='DELETE'||data.get('qty')==='0'?'Жазба жойылды':'Өзгерістер сақталды'))
      location.assign(next||location.href);return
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
async function chart(){
  const canvas=document.querySelector('canvas'),metric=document.querySelector('#metric')
  if(!canvas)return
  const res=await fetch('/api/readings'+location.search)
  if(!res.ok)return error('График жүктелмеді')
  const rows=(await res.json()).reverse()
  if(!rows.length){canvas.replaceWith('Өлшем табылмады');return}
  const dates=rows.map(r=>Date.parse(r.day))
  function draw(){
    const w=canvas.clientWidth,h=canvas.clientHeight,c=canvas.getContext('2d')
    canvas.width=w*2;canvas.height=h*2;c.scale(2,2)
    const values=rows.map(r=>r[metric.value])
    const min=Math.min(...values)-0.2,max=Math.max(...values)+0.2
    const points=values.map((v,i)=>[48+(w-75)*(rows.length===1?0.5:(dates[i]-dates[0])/(dates.at(-1)-dates[0])),18+(h-60)*(max-v)/(max-min)])
    c.font='13px Segoe UI';c.fillStyle='#466568'
    for(let i=0;i<=4;i++){
      const y=18+(h-60)*i/4
      c.fillText((max-(max-min)*i/4).toFixed(1),1,y+4)
      c.strokeStyle='#dfebeb';c.beginPath();c.moveTo(43,y);c.lineTo(w,y);c.stroke()
    }
    const fill=c.createLinearGradient(0,0,0,h)
    fill.addColorStop(0,'#6bd6bb80');fill.addColorStop(1,'#6bd6bb05')
    c.beginPath();points.forEach(([x,y])=>c.lineTo(x,y))
    c.lineWidth=3;c.strokeStyle='#008778';c.stroke()
    c.lineTo(points.at(-1)[0],h-42);c.lineTo(points[0][0],h-42);c.fillStyle=fill;c.fill()
    let last=-100
    points.forEach(([x,y],i)=>{
      c.fillStyle='white';c.beginPath();c.arc(x,y,4,0,7);c.fill();c.stroke()
      if(x-last>65){c.fillStyle='#466568';c.fillText(rows[i].day.slice(5).split('-').reverse().join('.'),x-17,h-12);last=x}
    })
  }
  metric.onchange=draw;window.onresize=draw;draw()
}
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
