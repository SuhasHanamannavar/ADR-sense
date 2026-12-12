const slides = [...document.querySelectorAll(".slide")];
const dots = [...document.querySelectorAll(".dots button")];
const caption = document.getElementById("slideCaption");
let idx = 0;
let timer = setInterval(next, 4200);

function show(i) {
  idx = i;
  slides.forEach((s, k) => s.classList.toggle("active", k === i));
  dots.forEach((d, k) => d.classList.toggle("on", k === i));
  caption.textContent = slides[i].dataset.caption;
}
function next() { show((idx + 1) % slides.length); reset(); }
function reset() { clearInterval(timer); timer = setInterval(next, 4200); }
dots.forEach((d, k) => d.addEventListener("click", () => { show(k); reset(); }));
show(0);
