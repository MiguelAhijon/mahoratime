// Obtenemos los elementos necesarios
const canvas = document.getElementById("canvasFirma");
const contexto = canvas.getContext("2d");
const formulario = canvas.closest("form");
const firmaDatos = document.getElementById("firmaDatos");

let dibujando = false;
let firmaRealizada = false;


// Empezamos a dibujar
canvas.addEventListener("mousedown", function (evento) {
    dibujando = true;
    firmaRealizada = true;

    contexto.beginPath();
    contexto.moveTo(evento.offsetX, evento.offsetY);
});


// Dibujamos mientras movemos el ratón
canvas.addEventListener("mousemove", function (evento) {

    if (!dibujando) {
        return;
    }

    contexto.lineTo(evento.offsetX, evento.offsetY);

    contexto.lineWidth = 2;
    contexto.lineCap = "round";

    contexto.stroke();
});


// Dejamos de dibujar
canvas.addEventListener("mouseup", function () {
    dibujando = false;
});

canvas.addEventListener("mouseleave", function () {
    dibujando = false;
});


// Borramos la firma
document.getElementById("borrarFirma").addEventListener("click", function () {

    contexto.clearRect(0, 0, canvas.width, canvas.height);

    firmaRealizada = false;
    firmaDatos.value = "";
});


// Antes de enviar el fichaje comprobamos que exista una firma
formulario.addEventListener("submit", function (evento) {

    if (!firmaRealizada) {
        // Impedimos enviar el fichaje
        evento.preventDefault();

        alert("Debes firmar antes de realizar el fichaje.");
        return;
    }

    // Convertimos el dibujo del canvas en datos de imagen
    firmaDatos.value = canvas.toDataURL("image/png");
});