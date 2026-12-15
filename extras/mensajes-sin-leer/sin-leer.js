// Escribe al final del titulo cuantos hay sin leer: "... · 3 sin leer". La barra (Ventanita.py) lo toma de ahi.
// Solo mira numeros y etiquetas de la pagina: no lee mensajes, no guarda nada y no se conecta a ningun sitio.
(() => {
  const MARCA = / · \d+ sin leer$/;
  const NO_LEIDO = /unread|no le[ií]d|sin leer/i;
  const numero = t => parseInt((t.match(/\d[\d.,]*/) || ["0"])[0].replace(/\D/g, ""), 10) || 0;

  // WhatsApp, como app instalada, entrega su numero al icono: se escucha cual es
  let insignia = null;
  if (navigator.setAppBadge) {
    const poner = navigator.setAppBadge.bind(navigator), quitar = navigator.clearAppBadge.bind(navigator);
    navigator.setAppBadge = n => { insignia = n === undefined ? 1 : Number(n) || 0; pronto(); return poner(n); };
    navigator.clearAppBadge = () => { insignia = 0; pronto(); return quitar(); };
  }

  const contar = {
    "web.whatsapp.com": () => {
      const lista = document.querySelector("#pane-side, #side") || document.body;
      if (!lista) return insignia;
      // un globito por chat con mensajes nuevos
      const globos = [...lista.querySelectorAll("[aria-label]")].filter(e => {
        const t = e.getAttribute("aria-label");
        return t.length < 60 && /\d/.test(t) && NO_LEIDO.test(t) && !e.querySelector("[aria-label]");
      });
      return Math.max(globos.length, insignia || 0);
    },
    "mail.google.com": () => {
      // en la bandeja lo dice el titulo: "Recibidos (3) - ..."; al leer un correo, el menu de la izquierda
      const titulo = document.title.match(/^(?:Recibidos|Inbox)(?: \(([\d.,]+)\))?(?: -|$)/);
      if (titulo) return numero(titulo[1] || "");
      const a = document.querySelector('a[href$="#inbox"]');
      if (!a) return null;
      const t = a.getAttribute("aria-label") || "";
      if (NO_LEIDO.test(t)) return numero(t);
      const fila = a.closest(".TO, [role='treeitem'], .aim") || a.parentElement.parentElement;
      return numero((fila && fila.textContent) || "");
    },
  }[location.hostname];
  if (!contar) return;

  const NOMBRE = location.hostname === "mail.google.com" ? "Gmail" : "WhatsApp";
  let espera = 0;
  function escribir() {
    espera = 0;
    const n = contar();
    const limpio = document.title.replace(MARCA, "");
    // WhatsApp puede dejar el titulo vacio: se le pone uno para que el numero llegue a la ventana
    const nuevo = n === null ? limpio : `${limpio || NOMBRE} · ${n} sin leer`;
    if (nuevo !== document.title) document.title = nuevo;
  }
  function pronto() { if (!espera) espera = setTimeout(escribir, 400); }

  new MutationObserver(pronto).observe(document, {
    subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ["aria-label"] });
  setInterval(escribir, 5000);
})();
