const slides=[...document.querySelectorAll(".slide")];
const dots=[...document.querySelectorAll(".dots button")];
let idx=0,timer;
function show(i){
  idx=i;
  slides.forEach((s,k)=>s.classList.toggle("active",k===i));
  dots.forEach((d,k)=>d.classList.toggle("on",k===i));
}
function next(){show((idx+1)%slides.length);reset()}
function reset(){clearInterval(timer);timer=setInterval(next,4200)}
dots.forEach((d,k)=>d.addEventListener("click",()=>{show(k);reset()}));
show(0);reset();

const io=new IntersectionObserver((es)=>{
  es.forEach(e=>{if(e.isIntersecting){e.target.classList.add("in");io.unobserve(e.target)}});
},{threshold:.12});
document.querySelectorAll(".reveal").forEach(el=>io.observe(el));
