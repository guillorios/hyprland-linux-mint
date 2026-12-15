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
      const lista = document.querySelector("#pane-side");
      if (!lista) return insignia;
      // un globito por chat con mensajes nuevos
      const globos = [...lista.querySelectorAll("[aria-label]")].filter(e => {
        const t = e.getAttribute("aria-label");
        return t.length < 60 && /\d/.test(t) && NO_LEIDO.test(t) && !e.querySelector("[aria-label]");
      });
      return Math.max(globos.length, insignia || 0);
    },
    "mail.google.com": () => {
      const a = document.querySelector('a[href$="#inbox"][aria-label], a[href$="#inbox"]');
      if (!a) return null;
      const t = a.getAttribute("aria-label") || "";
      return NO_LEIDO.test(t) ? numero(t) : 0;
    },
  }[location.hostname];
  if (!contar) return;

  let espera = 0;
  function escribir() {
    espera = 0;
    const n = contar();
    const limpio = document.title.replace(MARCA, "");
    const nuevo = n === null || !limpio ? limpio : `${limpio} · ${n} sin leer`;
    if (nuevo !== document.title) document.title = nuevo;
  }
  function pronto() { if (!espera) espera = setTimeout(escribir, 400); }

  new MutationObserver(pronto).observe(document, {
    subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ["aria-label"] });
  setInterval(escribir, 15000);
})();
