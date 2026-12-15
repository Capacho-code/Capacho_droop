import base64
from datetime import datetime
import json
from pathlib import Path
import re
import unicodedata
import urllib.parse
import uuid

import requests
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="Capacho droop",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
        .stTextInput > div > div > input:focus,
        .stNumberInput > div > div > input:focus,
        .stTextArea > div > div > textarea:focus,
        .stSelectbox > div > div > div:focus-within {
            border-color: #2563eb !important;
            box-shadow: 0 0 0 1px #2563eb !important;
        }
        .stAlert {
            border-color: #2563eb !important;
        }
        .card-img-box {
            position: relative;
            width: 100%;
            height: 240px;
            border-radius: 10px;
            overflow: hidden;
            background: rgba(128, 128, 128, 0.08);
            display: flex;
            align-items: center;
            justify-content: center;
            margin-bottom: 6px;
            border: 1px solid rgba(148, 163, 184, 0.12);
        }
        .card-img-box img {
            width: 100%;
            height: 100%;
            object-fit: cover;
            object-position: center;
            display: block;
        }
        .modal-img-box {
            width: 100%;
            max-height: 420px;
            border-radius: 10px;
            overflow: hidden;
            background: rgba(128, 128, 128, 0.08);
            padding: 8px;
            box-sizing: border-box;
            display: flex;
            align-items: center;
            justify-content: center;
            margin-bottom: 10px;
        }
        .modal-img-box img {
            max-width: 100%;
            max-height: 400px;
            width: auto;
            height: auto;
            object-fit: contain;
            display: block;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

CATALOGO_PATH = Path("productos.json")
SUGERENCIAS_PATH = Path("sugerencias.json")
RESENAS_PATH = Path("resenas.json")
MAX_PALABRAS_RESENA = 100

PRODUCTOS_BASE = [
    {
        "nombre": "Creatina Monohidratada 300g",
        "categoria": "Suplementos / Fitness",
        "precio_venta": 95000,
        "costo_proveedor": 52000,
        "flete": 14000,
        "descripcion": "Presentación de 300g para rutinas de fuerza y rendimiento.",
        "imagenes": [],
    },
    {
        "nombre": "Proteína Whey 2 lb",
        "categoria": "Suplementos / Fitness",
        "precio_venta": 165000,
        "costo_proveedor": 105000,
        "flete": 16000,
        "descripcion": "Suplemento proteico en polvo para apoyo post-entrenamiento.",
        "imagenes": [],
    },
]

PALABRAS_PROHIBIDAS = {
    "puta",
    "puto",
    "putas",
    "putos",
    "gonorrea",
    "gonorreas",
    "hdp",
    "hijueputa",
    "hijueputas",
    "hp",
    "malparido",
    "malparida",
    "malparidos",
    "malparidas",
    "pirobo",
    "piroba",
    "pirobos",
    "carechimba",
    "chimba",
    "verga",
    "vergas",
    "pendejo",
    "pendeja",
    "pendejos",
    "cabron",
    "cabrona",
    "cabrones",
    "chinga",
    "chingar",
    "chingada",
    "culero",
    "culera",
    "marica",
    "maricon",
    "maricones",
    "zorra",
    "zorras",
    "perra",
    "perras",
    "mierda",
    "mierdas",
    "imbecil",
    "idiota",
    "estupido",
    "estupida",
    "bastardo",
    "bastarda",
    "mamon",
    "mamona",
    "jodete",
    "follarte",
    "follar",
}


def contar_palabras(texto: str) -> int:
    return len([p for p in (texto or "").strip().split() if p])


def limpiar_texto_filtro(texto: str) -> str:
    sin_tildes = "".join(
        c
        for c in unicodedata.normalize("NFD", texto.lower())
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9\s]", " ", sin_tildes)


def contiene_insultos(*textos: str) -> bool:
    combinado = " ".join(t for t in textos if t)
    limpio = limpiar_texto_filtro(combinado)
    tokens = set(limpio.split())
    if tokens & PALABRAS_PROHIBIDAS:
        return True
    for palabra in PALABRAS_PROHIBIDAS:
        if len(palabra) >= 5 and palabra in limpio.replace(" ", ""):
            return True
    return False


def estrellas_doradas_html(valor: float, tamano_px: int = 16) -> str:
    llenas = max(0, min(5, int(round(float(valor)))))
    vacias = 5 - llenas
    doradas = "".join(
        f'<span style="color:#f59e0b; font-size:{tamano_px}px; line-height:1;">★</span>'
        for _ in range(llenas)
    )
    grises = "".join(
        f'<span style="color:#6b7280; opacity:0.45; font-size:{tamano_px}px; line-height:1;">☆</span>'
        for _ in range(vacias)
    )
    return f'<span style="display:inline-flex; align-items:center; gap:1px; vertical-align:middle;">{doradas}{grises}</span>'


def obtener_categorias(productos: list[dict]) -> list[str]:
    ordenadas: list[str] = []
    vistas: set[str] = set()
    for p in productos:
        cat = str(p.get("categoria", "")).strip() or "General"
        clave = cat.lower()
        if clave not in vistas:
            vistas.add(clave)
            ordenadas.append(cat)
    return ordenadas


def parsear_urls_imagenes(texto_o_lista) -> list[str]:
    urls: list[str] = []
    if isinstance(texto_o_lista, list):
        for item in texto_o_lista:
            u = str(item or "").strip()
            if u and u not in urls:
                urls.append(u)
    elif isinstance(texto_o_lista, str):
        for linea in re.split(r"[\r\n,]+", texto_o_lista):
            u = linea.strip()
            if u and u not in urls:
                urls.append(u)
    return urls


def obtener_imagenes_producto(prod: dict) -> list[str]:
    lista = parsear_urls_imagenes(prod.get("imagenes"))
    if lista:
        return lista
    img_unica = str(prod.get("imagen", "") or "").strip()
    return [img_unica] if img_unica else []


def get_secret(key: str, default: str = "") -> str:
    try:
        val = st.secrets.get(key, default)
        return str(val).strip() if val is not None else default
    except Exception:
        return default


GITHUB_TOKEN = get_secret("GITHUB_TOKEN", "")
GITHUB_REPO = get_secret("GITHUB_REPO", "")
GITHUB_FILE = get_secret("GITHUB_FILE", "productos.json")
GITHUB_SUGERENCIAS_FILE = get_secret("GITHUB_SUGERENCIAS_FILE", "sugerencias.json")
GITHUB_RESENAS_FILE = get_secret("GITHUB_RESENAS_FILE", "resenas.json")
GITHUB_BRANCH = get_secret("GITHUB_BRANCH", "main")
CLAVE_ADMIN = get_secret("CLAVE_ADMIN", "eltemach12")


def normalizar_lista(data) -> list[dict]:
    if not isinstance(data, list):
        return []
    limpia = []
    for item in data:
        if isinstance(item, dict):
            fila = dict(item)
            fila.setdefault("nombre", "Producto")
            imgs = obtener_imagenes_producto(fila)
            fila["imagenes"] = imgs
            fila["imagen"] = imgs[0] if imgs else ""
            fila.setdefault("categoria", "General")
            fila.setdefault("descripcion", "Producto disponible bajo pedido.")
            fila.setdefault("precio_venta", 0)
            fila.setdefault("costo_proveedor", 0)
            fila.setdefault("flete", 0)
            limpia.append(fila)
    return limpia


def normalizar_sugerencias(data) -> list[dict]:
    if not isinstance(data, list):
        return []
    limpia = []
    for item in data:
        if isinstance(item, dict):
            fila = dict(item)
            fila.setdefault("id", str(uuid.uuid4())[:8])
            fila.setdefault("producto", "Producto sugerido")
            fila.setdefault("categoria", "General")
            fila.setdefault("detalle", "")
            fila.setdefault("contacto", "Anónimo")
            fila.setdefault("fecha", "")
            limpia.append(fila)
    return limpia


def normalizar_resenas(data) -> list[dict]:
    if not isinstance(data, list):
        return []
    limpia = []
    for item in data:
        if isinstance(item, dict):
            fila = dict(item)
            fila.setdefault("id", str(uuid.uuid4())[:8])
            fila.setdefault("producto_nombre", "")
            fila.setdefault("autor_id", "")
            fila.setdefault("autor", "Cliente")
            try:
                est = int(fila.get("estrellas", 5))
            except Exception:
                est = 5
            fila["estrellas"] = max(1, min(5, est))
            fila.setdefault("comentario", "")
            fila.setdefault("fecha", "")
            limpia.append(fila)
    return limpia


def github_headers() -> dict:
    return {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def cargar_json_github(ruta_archivo: str) -> tuple[list | None, str | None]:
    if not (GITHUB_TOKEN and GITHUB_REPO):
        return None, None
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{ruta_archivo}"
    params = {"ref": GITHUB_BRANCH}
    resp = requests.get(url, headers=github_headers(), params=params, timeout=15)
    if resp.status_code == 200:
        payload = resp.json()
        sha = payload.get("sha")
        contenido_b64 = payload.get("content", "")
        texto = base64.b64decode(contenido_b64).decode("utf-8")
        return json.loads(texto), sha
    if resp.status_code == 404:
        return [], None
    raise RuntimeError(f"Error leyendo {ruta_archivo} en GitHub ({resp.status_code}): {resp.text}")


def guardar_json_github(
    ruta_archivo: str, lista: list[dict], mensaje_commit: str
) -> tuple[bool, str]:
    if not (GITHUB_TOKEN and GITHUB_REPO):
        return False, "Falta configurar GITHUB_TOKEN o GITHUB_REPO en Streamlit Secrets."

    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{ruta_archivo}"
    params = {"ref": GITHUB_BRANCH}
    sha_actual = None

    get_resp = requests.get(url, headers=github_headers(), params=params, timeout=15)
    if get_resp.status_code == 200:
        sha_actual = get_resp.json().get("sha")
    elif get_resp.status_code not in (200, 404):
        return False, f"No se pudo consultar {ruta_archivo} en GitHub ({get_resp.status_code})."

    contenido_texto = json.dumps(lista, ensure_ascii=False, indent=2) + "\n"
    contenido_b64 = base64.b64encode(contenido_texto.encode("utf-8")).decode("utf-8")

    body = {
        "message": mensaje_commit,
        "content": contenido_b64,
        "branch": GITHUB_BRANCH,
    }
    if sha_actual:
        body["sha"] = sha_actual

    put_resp = requests.put(url, headers=github_headers(), json=body, timeout=15)
    if put_resp.status_code in (200, 201):
        return True, "Guardado permanente en GitHub."
    return False, f"Error al escribir {ruta_archivo} en GitHub ({put_resp.status_code}): {put_resp.text}"


def cargar_productos() -> list[dict]:
    try:
        raw_gh, sha_gh = cargar_json_github(GITHUB_FILE)
        if raw_gh is not None:
            data_gh = normalizar_lista(raw_gh)
            st.session_state.github_sha = sha_gh
            CATALOGO_PATH.write_text(
                json.dumps(data_gh, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            return data_gh
    except Exception as exc:
        st.session_state.sync_aviso = f"Aviso GitHub: {exc}"

    if CATALOGO_PATH.exists():
        try:
            data = normalizar_lista(json.loads(CATALOGO_PATH.read_text(encoding="utf-8")))
            if len(data) > 0:
                return data
        except Exception:
            pass

    CATALOGO_PATH.write_text(
        json.dumps(PRODUCTOS_BASE, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return [dict(p) for p in PRODUCTOS_BASE]


def cargar_sugerencias() -> list[dict]:
    try:
        raw_gh, _ = cargar_json_github(GITHUB_SUGERENCIAS_FILE)
        if raw_gh is not None:
            data_gh = normalizar_sugerencias(raw_gh)
            SUGERENCIAS_PATH.write_text(
                json.dumps(data_gh, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            return data_gh
    except Exception:
        pass

    if SUGERENCIAS_PATH.exists():
        try:
            return normalizar_sugerencias(
                json.loads(SUGERENCIAS_PATH.read_text(encoding="utf-8"))
            )
        except Exception:
            pass

    SUGERENCIAS_PATH.write_text("[]\n", encoding="utf-8")
    return []


def cargar_resenas() -> list[dict]:
    try:
        raw_gh, _ = cargar_json_github(GITHUB_RESENAS_FILE)
        if raw_gh is not None:
            data_gh = normalizar_resenas(raw_gh)
            RESENAS_PATH.write_text(
                json.dumps(data_gh, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            return data_gh
    except Exception:
        pass

    if RESENAS_PATH.exists():
        try:
            return normalizar_resenas(
                json.loads(RESENAS_PATH.read_text(encoding="utf-8"))
            )
        except Exception:
            pass

    RESENAS_PATH.write_text("[]\n", encoding="utf-8")
    return []


def persistir_catalogo(lista: list[dict], mensaje_commit: str) -> tuple[bool, str]:
    CATALOGO_PATH.write_text(
        json.dumps(lista, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return guardar_json_github(GITHUB_FILE, lista, mensaje_commit)


def persistir_sugerencias(lista: list[dict], mensaje_commit: str) -> tuple[bool, str]:
    SUGERENCIAS_PATH.write_text(
        json.dumps(lista, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return guardar_json_github(GITHUB_SUGERENCIAS_FILE, lista, mensaje_commit)


def persistir_resenas(lista: list[dict], mensaje_commit: str) -> tuple[bool, str]:
    RESENAS_PATH.write_text(
        json.dumps(lista, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return guardar_json_github(GITHUB_RESENAS_FILE, lista, mensaje_commit)


def obtener_resenas_producto(nombre_producto: str) -> list[dict]:
    objetivo = (nombre_producto or "").strip().lower()
    return [
        r
        for r in st.session_state.resenas
        if str(r.get("producto_nombre", "")).strip().lower() == objetivo
    ]


def buscar_resena_usuario(nombre_producto: str, usuario_id: str) -> dict | None:
    if not usuario_id:
        return None
    objetivo = (nombre_producto or "").strip().lower()
    for r in st.session_state.resenas:
        if (
            str(r.get("producto_nombre", "")).strip().lower() == objetivo
            and str(r.get("autor_id", "")).strip() == usuario_id
        ):
            return r
    return None


def calcular_promedio_estrellas(nombre_producto: str) -> tuple[float, int]:
    lista_r = obtener_resenas_producto(nombre_producto)
    cantidad = len(lista_r)
    if cantidad == 0:
        return 0.0, 0
    suma = sum(int(r.get("estrellas", 5)) for r in lista_r)
    return round(suma / cantidad, 1), cantidad


def editar_producto(indice: int, datos_actualizados: dict) -> tuple[bool, str]:
    if 0 <= indice < len(st.session_state.productos):
        nombre_anterior = st.session_state.productos[indice].get("nombre", "")
        nombre_nuevo = datos_actualizados.get("nombre", "")
        st.session_state.productos[indice] = datos_actualizados

        if nombre_anterior and nombre_nuevo and nombre_anterior != nombre_nuevo:
            actualizo_resenas = False
            for r in st.session_state.resenas:
                if str(r.get("producto_nombre", "")).strip().lower() == nombre_anterior.strip().lower():
                    r["producto_nombre"] = nombre_nuevo
                    actualizo_resenas = True
            if actualizo_resenas:
                persistir_resenas(
                    st.session_state.resenas,
                    f"Actualizar nombre en reseñas: {nombre_nuevo}",
                )

        return persistir_catalogo(
            st.session_state.productos,
            f"Editar producto: {nombre_nuevo}",
        )
    return False, "Índice inválido."


def eliminar_producto(indice: int) -> tuple[bool, str]:
    if 0 <= indice < len(st.session_state.productos):
        eliminado = st.session_state.productos.pop(indice)
        nombre_el = eliminado.get("nombre", "producto")
        return persistir_catalogo(
            st.session_state.productos,
            f"Eliminar producto: {nombre_el}",
        )
    return False, "Índice inválido."


def eliminar_sugerencia(indice: int) -> tuple[bool, str]:
    if 0 <= indice < len(st.session_state.sugerencias):
        eliminada = st.session_state.sugerencias.pop(indice)
        nombre_sug = eliminada.get("producto", "sugerencia")
        return persistir_sugerencias(
            st.session_state.sugerencias,
            f"Eliminar sugerencia: {nombre_sug}",
        )
    return False, "Índice inválido."


def eliminar_resena_por_id(resena_id: str) -> tuple[bool, str]:
    antes = len(st.session_state.resenas)
    st.session_state.resenas = [
        r for r in st.session_state.resenas if r.get("id") != resena_id
    ]
    if len(st.session_state.resenas) < antes:
        return persistir_resenas(
            st.session_state.resenas,
            f"Eliminar reseña {resena_id}",
        )
    return False, "Reseña no encontrada."


@st.dialog("Imagen completa", width="small")
def modal_imagen_completa(nombre_prod: str, imgs: list[str], idx_inicial: int, state_key: str) -> None:
    if not imgs:
        st.info("Este producto no tiene imágenes disponibles.")
        return

    idx_actual = st.session_state.get(state_key, idx_inicial) % len(imgs)
    st.session_state[state_key] = idx_actual

    st.markdown(f"**{nombre_prod}**")
    st.markdown(
        f'<div class="modal-img-box"><img src="{imgs[idx_actual]}" alt="{nombre_prod}"/></div>',
        unsafe_allow_html=True,
    )

    if len(imgs) > 1:
        c_prev, c_info, c_next = st.columns([1, 2, 1])
        with c_prev:
            if st.button("◀", key=f"m_prev_{state_key}", use_container_width=True):
                st.session_state[state_key] = (idx_actual - 1) % len(imgs)
                st.rerun()
        with c_info:
            st.markdown(
                f"<div style='text-align:center; font-size:12px; opacity:0.8; padding-top:6px;'>{idx_actual + 1} / {len(imgs)}</div>",
                unsafe_allow_html=True,
            )
        with c_next:
            if st.button("▶", key=f"m_next_{state_key}", use_container_width=True):
                st.session_state[state_key] = (idx_actual + 1) % len(imgs)
                st.rerun()


def montar_boton_debajo_imagen(marcador: str, img_box_id: str) -> None:
    """Ajusta el botón justo debajo del cuadro de imagen para que tenga su mismo tamaño y lo active al tocar la imagen."""
    json_marcador = json.dumps(marcador)
    json_box_id = json.dumps(img_box_id)
    html_layer = f"""
    <script>
      (function() {{
        const MARKER = {json_marcador};
        const BOX_ID = {json_box_id};
        const doc = window.parent ? window.parent.document : document;

        function wireLayer() {{
          const imgBox = doc.getElementById(BOX_ID);
          const buttons = doc.querySelectorAll('button');
          let btn = null;

          for (const b of buttons) {{
            if (b.dataset && b.dataset.layerMarker === MARKER) {{
              btn = b;
              break;
            }}
            if (b.innerText && b.innerText.trim() === MARKER) {{
              btn = b;
              btn.dataset.layerMarker = MARKER;
              btn.textContent = "";
              btn.setAttribute("aria-label", "Abrir imagen");
              break;
            }}
          }}

          if (!btn || !imgBox) return;

          const rect = imgBox.getBoundingClientRect();
          if (!rect.width || !rect.height) return;

          const stBtn = btn.closest('[data-testid="stButton"]');
          if (stBtn) {{
            stBtn.style.cssText = [
              "position: fixed",
              "top: " + rect.top + "px",
              "left: " + rect.left + "px",
              "width: " + rect.width + "px",
              "height: " + rect.height + "px",
              "margin: 0",
              "padding: 0",
              "z-index: 20",
              "background: transparent"
            ].join(";") + ";";
          }}

          btn.style.cssText = [
            "width: 100%",
            "height: 100%",
            "min-height: 100%",
            "background: transparent",
            "border: none",
            "box-shadow: none",
            "color: transparent",
            "cursor: pointer",
            "padding: 0",
            "margin: 0"
          ].join(";") + ";";
        }}

        wireLayer();
        setTimeout(wireLayer, 100);
        setTimeout(wireLayer, 300);
        setTimeout(wireLayer, 700);
        window.parent.addEventListener("scroll", wireLayer, true);
        window.parent.addEventListener("resize", wireLayer);
      }})();
    </script>
    """
    components.html(html_layer, height=0, scrolling=False)


def render_galeria_producto(prod: dict, clave_base: str) -> None:
    imgs = obtener_imagenes_producto(prod)
    nombre = str(prod.get("nombre", "Producto"))

    if not imgs:
        st.markdown(
            '<div class="card-img-box"><span>Sin foto</span></div>',
            unsafe_allow_html=True,
        )
        return

    idx_key = f"img_idx_{clave_base}"
    idx_actual = st.session_state.get(idx_key, 0) % len(imgs)
    st.session_state[idx_key] = idx_actual

    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", f"box_{clave_base}")
    st.markdown(
        f'<div id="{safe_id}" class="card-img-box"><img src="{imgs[idx_actual]}" alt="{nombre}"/></div>',
        unsafe_allow_html=True,
    )

    marcador = f"__LAYER_BTN__{clave_base}"
    if st.button(marcador, key=f"btn_img_{clave_base}", use_container_width=True):
        modal_imagen_completa(nombre, imgs, idx_actual, idx_key)

    montar_boton_debajo_imagen(marcador, safe_id)

    if len(imgs) > 1:
        c_prev, c_info, c_next = st.columns([1, 2, 1])
        with c_prev:
            if st.button("◀", key=f"prev_{clave_base}", use_container_width=True):
                st.session_state[idx_key] = (idx_actual - 1) % len(imgs)
                st.rerun()
        with c_info:
            st.markdown(
                f"<div style='text-align:center; font-size:12px; opacity:0.8; padding-top:6px;'>{idx_actual + 1} / {len(imgs)}</div>",
                unsafe_allow_html=True,
            )
        with c_next:
            if st.button("▶", key=f"next_{clave_base}", use_container_width=True):
                st.session_state[idx_key] = (idx_actual + 1) % len(imgs)
                st.rerun()


def render_panel_resenas_producto(prod_nombre: str, usuario_actual_id: str, clave_suffix: str) -> None:
    resenas_prod = obtener_resenas_producto(prod_nombre)
    prom_act, cant_act = calcular_promedio_estrellas(prod_nombre)
    resena_propia = buscar_resena_usuario(prod_nombre, usuario_actual_id)

    with st.container(border=True):
        h_izq, h_der = st.columns([5, 1])
        with h_izq:
            if cant_act > 0:
                st.markdown(
                    f'{estrellas_doradas_html(prom_act, tamano_px=14)} '
                    f'<span style="font-size:12px; color:#9ca3af;"><strong>{prom_act:.1f}/5</strong> ({cant_act})</span>',
                    unsafe_allow_html=True,
                )
            else:
                st.caption("Sin calificaciones aún")
        with h_der:
            if st.button("✖", key=f"cerrar_res_{clave_suffix}", use_container_width=True):
                st.session_state.producto_resenas_abierto = None
                st.rerun()

        if resena_propia:
            with st.form(f"form_editar_resena_{clave_suffix}_{resena_propia.get('id')}"):
                est_actual = int(resena_propia.get("estrellas", 5))
                estrellas_edit = st.selectbox(
                    "Tu calificación",
                    options=[5, 4, 3, 2, 1],
                    index=[5, 4, 3, 2, 1].index(est_actual) if est_actual in [5, 4, 3, 2, 1] else 0,
                    format_func=lambda x: f"{'⭐' * x} ({x})",
                )
                comentario_edit = st.text_area(
                    f"Comentario (opcional, máx. {MAX_PALABRAS_RESENA} palabras)",
                    value=str(resena_propia.get("comentario", "")),
                    height=65,
                )
                b1, b2 = st.columns(2)
                with b1:
                    guardar_ed_res = st.form_submit_button("Guardar")
                with b2:
                    borrar_ed_res = st.form_submit_button("Borrar")

            if guardar_ed_res:
                n_pal = contar_palabras(comentario_edit)
                if n_pal > MAX_PALABRAS_RESENA:
                    st.error(f"Máx. {MAX_PALABRAS_RESENA} palabras.")
                elif contiene_insultos(comentario_edit):
                    st.error("Sin groserías, por favor.")
                else:
                    for r in st.session_state.resenas:
                        if r.get("id") == resena_propia.get("id"):
                            r["estrellas"] = int(estrellas_edit)
                            r["comentario"] = comentario_edit.strip()
                            r["fecha"] = datetime.now().strftime("%Y-%m-%d %H:%M") + " (editada)"
                    persistir_resenas(st.session_state.resenas, f"Editar reseña en {prod_nombre}")
                    st.rerun()

            if borrar_ed_res:
                eliminar_resena_por_id(resena_propia.get("id", ""))
                st.rerun()
        else:
            with st.form(f"form_nueva_resena_{clave_suffix}", clear_on_submit=True):
                estrellas_sel = st.selectbox(
                    "Calificación",
                    options=[5, 4, 3, 2, 1],
                    format_func=lambda x: f"{'⭐' * x} ({x})",
                )
                autor_res = st.text_input("Nombre (opcional)", placeholder="Tu nombre")
                comentario_res = st.text_area(
                    f"Comentario (opcional, máx. {MAX_PALABRAS_RESENA} palabras)",
                    placeholder="Breve opinión...",
                    height=65,
                )
                enviar_res = st.form_submit_button("Publicar")

            if enviar_res:
                n_pal = contar_palabras(comentario_res)
                if n_pal > MAX_PALABRAS_RESENA:
                    st.error(f"Máx. {MAX_PALABRAS_RESENA} palabras.")
                elif contiene_insultos(autor_res, comentario_res):
                    st.error("Sin groserías, por favor.")
                else:
                    nueva_res = {
                        "id": f"res-{uuid.uuid4().hex[:6]}",
                        "producto_nombre": prod_nombre,
                        "autor_id": usuario_actual_id,
                        "autor": autor_res.strip() or "Cliente",
                        "estrellas": int(estrellas_sel),
                        "comentario": comentario_res.strip(),
                        "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    }
                    st.session_state.resenas.append(nueva_res)
                    persistir_resenas(
                        st.session_state.resenas,
                        f"Nueva reseña ({estrellas_sel}★) en {prod_nombre}",
                    )
                    st.rerun()

        for r_item in reversed(resenas_prod[-5:]):
            est_num = int(r_item.get("estrellas", 5))
            est_html = estrellas_doradas_html(est_num, tamano_px=13)
            es_mia = r_item.get("autor_id") == usuario_actual_id
            marca_mia = " *(tú)*" if es_mia else ""
            st.markdown(
                f'<div style="font-size:13px; padding:4px 0; border-top:1px solid rgba(128,128,128,0.18);">'
                f'<strong>{r_item.get("autor", "Cliente")}</strong>{marca_mia} · {est_html}'
                f'</div>',
                unsafe_allow_html=True,
            )
            if r_item.get("comentario"):
                st.caption(r_item.get("comentario", ""))
            if st.session_state.es_admin:
                if st.button("🗑️ Eliminar reseña", key=f"del_res_{clave_suffix}_{r_item.get('id')}"):
                    eliminar_resena_por_id(r_item.get("id", ""))
                    st.rerun()


def render_sugerencias_en_vivo(productos_lista: list[dict], clave_admin: str) -> None:
    datos_min = [
        {
            "nombre": str(p.get("nombre", "")),
            "categoria": str(p.get("categoria", "General")),
            "precio": f"${int(p.get('precio_venta', 0)):,.0f} COP",
        }
        for p in productos_lista
    ]
    json_productos = json.dumps(datos_min, ensure_ascii=False)
    json_clave = json.dumps(clave_admin or "", ensure_ascii=False)

    html_code = f"""
    <script>
      (function() {{
        const ITEMS = {json_productos};
        const SECRET = {json_clave};
        const doc = window.parent ? window.parent.document : document;
        const BOX_ID = "capacho-live-suggestions";

        function ensureBox(inp) {{
          let box = doc.getElementById(BOX_ID);
          if (!box && inp) {{
            const anchor = inp.closest('[data-testid="stTextInput"]') || inp.parentElement;
            if (anchor && anchor.parentElement) {{
              box = doc.createElement("div");
              box.id = BOX_ID;
              box.style.cssText = "display:none; width:100%; box-sizing:border-box; margin-top:6px; border:1px solid rgba(148,163,184,0.28); border-radius:10px; padding:6px; background:#111827; color:#f3f4f6; font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif; z-index:50;";
              anchor.insertAdjacentElement("afterend", box);
            }}
          }}
          return box;
        }}

        function findSearchInput() {{
          const inputs = doc.querySelectorAll('input[aria-label="Buscar producto"]');
          return inputs.length ? inputs[0] : null;
        }}

        function setInputValueAndSubmit(val) {{
          const inp = findSearchInput();
          if (!inp) return;
          const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
          nativeSetter.call(inp, val);
          inp.dispatchEvent(new Event("input", {{ bubbles: true }}));
          inp.dispatchEvent(new Event("change", {{ bubbles: true }}));
          inp.dispatchEvent(new KeyboardEvent("keydown", {{ key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true }}));
        }}

        function renderSuggestions() {{
          const inp = findSearchInput();
          if (!inp) return;
          const box = ensureBox(inp);
          if (!box) return;

          const q = (inp.value || "").trim();
          if (!q || (SECRET && q === SECRET)) {{
            box.style.display = "none";
            box.innerHTML = "";
            return;
          }}

          const ql = q.toLowerCase();
          const matches = ITEMS.filter(p =>
            p.nombre.toLowerCase().includes(ql) || p.categoria.toLowerCase().includes(ql)
          ).slice(0, 5);

          if (!matches.length) {{
            box.style.display = "none";
            box.innerHTML = "";
            return;
          }}

          box.style.display = "block";
          box.innerHTML = "";
          matches.forEach(item => {{
            const row = doc.createElement("div");
            row.style.cssText = "display:flex; justify-content:space-between; align-items:center; gap:10px; padding:7px 10px; border-radius:8px; cursor:pointer; font-size:13px; color:#f3f4f6; box-sizing:border-box; width:100%;";
            row.onmouseenter = () => row.style.background = "rgba(37,99,235,0.22)";
            row.onmouseleave = () => row.style.background = "transparent";

            const left = doc.createElement("div");
            left.style.cssText = "min-width:0; flex:1; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;";
            left.innerHTML = "<span style='margin-right:6px;'>🔎</span><strong style='color:#f9fafb;'>" + item.nombre + "</strong> <span style='color:#9ca3af; font-size:12px;'>· " + item.categoria + "</span>";

            const right = doc.createElement("span");
            right.style.cssText = "font-size:12px; font-weight:600; color:#60a5fa; white-space:nowrap; flex-shrink:0;";
            right.textContent = item.precio;

            row.appendChild(left);
            row.appendChild(right);
            row.onclick = () => setInputValueAndSubmit(item.nombre);
            box.appendChild(row);
          }});
        }}

        function attach() {{
          const inp = findSearchInput();
          if (inp && !inp.dataset.sugBound) {{
            inp.dataset.sugBound = "1";
            inp.addEventListener("input", renderSuggestions);
            inp.addEventListener("focus", renderSuggestions);
          }}
          renderSuggestions();
        }}

        attach();
        setInterval(attach, 350);
      }})();
    </script>
    """
    components.html(html_code, height=0, scrolling=False)


if "usuario_id" not in st.session_state:
    st.session_state.usuario_id = f"u_{uuid.uuid4().hex[:10]}"

if "productos" not in st.session_state:
    st.session_state.productos = cargar_productos()
if "sugerencias" not in st.session_state:
    st.session_state.sugerencias = cargar_sugerencias()
if "resenas" not in st.session_state:
    st.session_state.resenas = cargar_resenas()
if "es_admin" not in st.session_state:
    st.session_state.es_admin = False
if "sync_aviso" not in st.session_state:
    st.session_state.sync_aviso = ""
if "busqueda_texto" not in st.session_state:
    st.session_state.busqueda_texto = ""
if "buzon_abierto" not in st.session_state:
    st.session_state.buzon_abierto = False
if "categoria_seleccionada" not in st.session_state:
    st.session_state.categoria_seleccionada = "Todas"
if "producto_resenas_abierto" not in st.session_state:
    st.session_state.producto_resenas_abierto = None

nombre_tienda = "Capacho droop"
whatsapp_num = "573128754385"
usuario_actual_id = st.session_state.usuario_id


def procesar_busqueda() -> None:
    texto = st.session_state.get("input_buscador", "").strip()
    if CLAVE_ADMIN and texto == CLAVE_ADMIN:
        st.session_state.es_admin = True
        st.session_state.busqueda_texto = ""
        st.session_state.input_buscador = ""
    else:
        st.session_state.busqueda_texto = texto


# Encabezado con botón compacto de buzón arriba a la derecha
col_header, col_btn_buzon = st.columns([5, 1])
with col_header:
    st.title(nombre_tienda)
    st.caption("Catálogo disponible con pedido directo por WhatsApp.")
with col_btn_buzon:
    st.write("")
    etq_buzon = "✖ Cerrar" if st.session_state.buzon_abierto else "💡 Sugerir"
    if st.button(etq_buzon, use_container_width=True):
        st.session_state.buzon_abierto = not st.session_state.buzon_abierto
        st.rerun()

# Buzón compacto de sugerencias cuando se abre
if st.session_state.buzon_abierto:
    with st.container(border=True):
        st.markdown("**Sugerir un producto**")
        with st.form("form_buzon_sugerencias", clear_on_submit=True):
            sug_producto = st.text_input("Producto *", placeholder="Ej. Creatina, magnesio...")
            sug_contacto = st.text_input("Contacto (opcional)", placeholder="Nombre o WhatsApp")
            sug_detalle = st.text_area("Detalle (opcional)", placeholder="Presentación o nota...", height=65)
            enviar_sug = st.form_submit_button("Enviar")

        if enviar_sug:
            if not sug_producto.strip():
                st.info("Escribe el producto.")
            elif contiene_insultos(sug_producto, sug_contacto, sug_detalle):
                st.error("Sin groserías, por favor.")
            else:
                nueva_sug = {
                    "id": f"sug-{uuid.uuid4().hex[:6]}",
                    "producto": sug_producto.strip(),
                    "categoria": "General",
                    "detalle": sug_detalle.strip(),
                    "contacto": sug_contacto.strip() or "Anónimo",
                    "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
                }
                st.session_state.sugerencias.append(nueva_sug)
                persistir_sugerencias(
                    st.session_state.sugerencias,
                    f"Nueva sugerencia: {nueva_sug['producto']}",
                )
                st.success("¡Enviada!")

productos = st.session_state.productos
categorias_disp = ["Todas"] + obtener_categorias(productos)
if st.session_state.categoria_seleccionada not in categorias_disp:
    st.session_state.categoria_seleccionada = "Todas"

# Buscador + lista desplegable compacta de categorías + limpiar
col_busq, col_cat_pop, col_limp = st.columns([4.5, 1.4, 0.9])
with col_busq:
    st.text_input(
        "Buscar producto",
        key="input_buscador",
        placeholder="Escribe para ver sugerencias...",
        label_visibility="collapsed",
        on_change=procesar_busqueda,
    )
with col_cat_pop:
    etiqueta_cat = (
        f"📂 {st.session_state.categoria_seleccionada}"
        if st.session_state.categoria_seleccionada != "Todas"
        else "📂 Categorías"
    )
    with st.popover(etiqueta_cat, use_container_width=True):
        for cat_item in categorias_disp:
            es_activa = st.session_state.categoria_seleccionada == cat_item
            conteo = (
                len(productos)
                if cat_item == "Todas"
                else sum(
                    1
                    for p in productos
                    if str(p.get("categoria", "")).strip().lower() == cat_item.lower()
                )
            )
            prefijo = "✓ " if es_activa else ""
            if st.button(f"{prefijo}{cat_item} ({conteo})", key=f"cat_pop_{cat_item}", use_container_width=True):
                st.session_state.categoria_seleccionada = cat_item
                st.rerun()
with col_limp:
    if st.button("Limpiar", use_container_width=True):
        st.session_state.busqueda_texto = ""
        st.session_state.input_buscador = ""
        st.session_state.categoria_seleccionada = "Todas"
        st.rerun()

termino_activo = st.session_state.busqueda_texto.strip()
cat_activa = st.session_state.categoria_seleccionada

if cat_activa != "Todas":
    productos_base_cat = [
        p
        for p in productos
        if str(p.get("categoria", "")).strip().lower() == cat_activa.lower()
    ]
else:
    productos_base_cat = productos

# Sugerencias en vivo mientras escribes en el buscador
render_sugerencias_en_vivo(productos_base_cat, CLAVE_ADMIN)

if termino_activo and termino_activo != CLAVE_ADMIN:
    q = termino_activo.lower()
    productos_filtrados = [
        p
        for p in productos_base_cat
        if q in str(p.get("nombre", "")).lower()
        or q in str(p.get("categoria", "")).lower()
        or q in str(p.get("descripcion", "")).lower()
    ]
else:
    productos_filtrados = productos_base_cat

st.subheader(f"Productos · {cat_activa}" if cat_activa != "Todas" else "Productos")

if not productos_filtrados:
    st.info("No encontramos productos con ese filtro.")
else:
    cols = st.columns(3)
    for idx, prod in enumerate(productos_filtrados):
        with cols[idx % 3]:
            promedio, total_calif = calcular_promedio_estrellas(prod["nombre"])
            estrellas_html = estrellas_doradas_html(
                promedio if total_calif > 0 else 0, tamano_px=17
            )

            render_galeria_producto(prod, f"{idx}_{prod['nombre']}")
            st.markdown(f"### {prod['nombre']}")
            if total_calif > 0:
                st.markdown(
                    f'{estrellas_html} <span style="font-size:13px; color:#9ca3af; margin-left:4px;">'
                    f'<strong>{promedio:.1f}/5</strong> ({total_calif})</span>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f'{estrellas_html} <span style="font-size:13px; color:#9ca3af; margin-left:4px;">Sin calificaciones</span>',
                    unsafe_allow_html=True,
                )

            st.write(f"**Categoría:** {prod['categoria']}")
            st.write(prod["descripcion"])
            st.markdown(f"**Precio:** ${int(prod['precio_venta']):,.0f} COP")

            mensaje = (
                f"Hola, vi '{prod['nombre']}' (${int(prod['precio_venta']):,.0f} COP) "
                f"en {nombre_tienda} y quiero más información."
            )
            wa_url = (
                f"https://wa.me/{whatsapp_num}?text={urllib.parse.quote(mensaje)}"
            )
            st.link_button("Pedir por WhatsApp", wa_url, use_container_width=True)

            esta_abierto = st.session_state.producto_resenas_abierto == prod["nombre"]
            etiqueta_res = (
                "▲ Ocultar reseñas"
                if esta_abierto
                else f"💬 Ver o crear reseñas ({total_calif})"
            )
            if st.button(
                etiqueta_res,
                key=f"btn_resenas_{idx}_{prod['nombre']}",
                use_container_width=True,
            ):
                st.session_state.producto_resenas_abierto = (
                    None if esta_abierto else prod["nombre"]
                )
                st.rerun()

            if esta_abierto:
                render_panel_resenas_producto(
                    prod["nombre"],
                    usuario_actual_id,
                    f"card_{idx}_{prod['nombre']}",
                )

# Panel privado solo visible para el dueño autenticado
if st.session_state.es_admin:
    st.divider()
    col_titulo_admin, col_salir_admin = st.columns([4, 1])
    with col_titulo_admin:
        st.header("Panel privado — Capacho droop")
    with col_salir_admin:
        if st.button("Cerrar sesión admin", use_container_width=True):
            st.session_state.es_admin = False
            st.rerun()

    if not (GITHUB_TOKEN and GITHUB_REPO):
        st.info(
            "Para guardar cambios permanentes en productos.json dentro de GitHub, configura GITHUB_TOKEN y GITHUB_REPO en Streamlit Secrets."
        )
    elif st.session_state.sync_aviso:
        st.info(st.session_state.sync_aviso)

    total_sug = len(st.session_state.sugerencias)
    admin_tab1, admin_tab2, admin_tab3, admin_tab4, admin_tab5 = st.tabs(
        [
            "➕ Agregar Producto",
            "✏️ Editar Producto",
            "🧮 Calculadora de Margen",
            f"💡 Sugerencias ({total_sug})",
            "🗑️ Eliminar Producto",
        ]
    )

    with admin_tab1:
        st.subheader("Nuevo producto")
        categorias_existentes = obtener_categorias(st.session_state.productos)
        with st.form("form_nuevo_producto_admin", clear_on_submit=True):
            nombre_prod = st.text_input("Nombre del producto *")
            categoria_prod = st.text_input(
                "Categoría",
                value=categorias_existentes[0] if categorias_existentes else "Suplementos / Fitness",
            )

            c1, c2, c3 = st.columns(3)
            with c1:
                precio_prod = st.number_input("Precio de venta (COP) *", min_value=0, value=95000, step=1000)
            with c2:
                costo_prod = st.number_input("Costo proveedor (COP)", min_value=0, value=50000, step=1000)
            with c3:
                flete_prod = st.number_input("Flete estimado (COP)", min_value=0, value=14000, step=1000)

            urls_imgs = st.text_area(
                "URLs de imágenes (una por línea)",
                placeholder="https://...\nhttps://...",
                height=85,
            )
            desc_prod = st.text_area("Descripción", placeholder="Detalles, talla, color o presentación...")
            guardar_btn = st.form_submit_button("Guardar producto")

        if guardar_btn:
            if not nombre_prod.strip():
                st.info("Ponle un nombre al producto.")
            else:
                lista_imgs = parsear_urls_imagenes(urls_imgs)
                nuevo_prod = {
                    "nombre": nombre_prod.strip(),
                    "categoria": categoria_prod.strip() or "General",
                    "precio_venta": int(precio_prod),
                    "costo_proveedor": int(costo_prod),
                    "flete": int(flete_prod),
                    "descripcion": desc_prod.strip() or "Producto disponible bajo pedido.",
                    "imagenes": lista_imgs,
                    "imagen": lista_imgs[0] if lista_imgs else "",
                }
                st.session_state.productos.append(nuevo_prod)
                ok, msg = persistir_catalogo(
                    st.session_state.productos,
                    f"Agregar producto: {nuevo_prod['nombre']}",
                )
                if ok:
                    st.success(f"Guardado '{nuevo_prod['nombre']}' en GitHub.")
                else:
                    st.info(f"Guardado local. GitHub: {msg}")
                st.rerun()

    with admin_tab2:
        st.subheader("Editar producto existente")
        if not st.session_state.productos:
            st.info("No hay productos para editar.")
        else:
            opciones_ed = [f"{i + 1}. {p['nombre']}" for i, p in enumerate(st.session_state.productos)]
            seleccion_ed = st.selectbox("Producto a editar", opciones_ed)
            idx_ed = opciones_ed.index(seleccion_ed)
            prod_ed = st.session_state.productos[idx_ed]
            imgs_ed_actuales = "\n".join(obtener_imagenes_producto(prod_ed))

            with st.form("form_editar_producto_admin"):
                ed_nombre = st.text_input("Nombre del producto *", value=str(prod_ed.get("nombre", "")))
                ed_categoria = st.text_input("Categoría", value=str(prod_ed.get("categoria", "General")))

                ec1, ec2, ec3 = st.columns(3)
                with ec1:
                    ed_precio = st.number_input("Precio de venta (COP) *", min_value=0, value=int(prod_ed.get("precio_venta", 0)), step=1000)
                with ec2:
                    ed_costo = st.number_input("Costo proveedor (COP)", min_value=0, value=int(prod_ed.get("costo_proveedor", 0)), step=1000)
                with ec3:
                    ed_flete = st.number_input("Flete estimado (COP)", min_value=0, value=int(prod_ed.get("flete", 0)), step=1000)

                ed_imagenes = st.text_area(
                    "URLs de imágenes (una por línea)",
                    value=imgs_ed_actuales,
                    height=85,
                )
                ed_desc = st.text_area("Descripción del producto", value=str(prod_ed.get("descripcion", "")), height=110)
                guardar_ed_btn = st.form_submit_button("Guardar cambios")

            if guardar_ed_btn:
                if not ed_nombre.strip():
                    st.info("El producto necesita un nombre.")
                else:
                    lista_imgs_ed = parsear_urls_imagenes(ed_imagenes)
                    actualizado = {
                        "nombre": ed_nombre.strip(),
                        "categoria": ed_categoria.strip() or "General",
                        "precio_venta": int(ed_precio),
                        "costo_proveedor": int(ed_costo),
                        "flete": int(ed_flete),
                        "descripcion": ed_desc.strip() or "Producto disponible bajo pedido.",
                        "imagenes": lista_imgs_ed,
                        "imagen": lista_imgs_ed[0] if lista_imgs_ed else "",
                    }
                    ok, msg = editar_producto(idx_ed, actualizado)
                    if ok:
                        st.success(f"Cambios guardados en '{actualizado['nombre']}'.")
                    else:
                        st.info(f"Actualizado localmente. GitHub: {msg}")
                    st.rerun()

    with admin_tab3:
        st.subheader("Calculadora de Margen y Ganancia")
        usar_catalogo = st.checkbox("Cargar valores desde un producto del catálogo", value=True)

        base_costo = 52000
        base_flete = 14000
        base_venta = 95000

        if usar_catalogo and st.session_state.productos:
            opciones_calc = [f"{i + 1}. {p['nombre']}" for i, p in enumerate(st.session_state.productos)]
            sel_calc = st.selectbox("Producto de referencia", opciones_calc, key="sel_calc_prod")
            prod_calc = st.session_state.productos[opciones_calc.index(sel_calc)]
            base_costo = int(prod_calc.get("costo_proveedor", 0))
            base_flete = int(prod_calc.get("flete", 0))
            base_venta = int(prod_calc.get("precio_venta", 0))

        cc1, cc2, cc3, cc4 = st.columns(4)
        with cc1:
            calc_costo = st.number_input("Costo proveedor (COP)", min_value=0, value=base_costo, step=1000, key="calc_costo")
        with cc2:
            calc_flete = st.number_input("Flete por unidad (COP)", min_value=0, value=base_flete, step=1000, key="calc_flete")
        with cc3:
            calc_venta = st.number_input("Precio de venta (COP)", min_value=0, value=base_venta, step=1000, key="calc_venta")
        with cc4:
            calc_unidades = st.number_input("Unidades estimadas", min_value=1, value=1, step=1, key="calc_unidades")

        costo_total_unit = int(calc_costo) + int(calc_flete)
        ganancia_unit = int(calc_venta) - costo_total_unit
        ganancia_total = ganancia_unit * int(calc_unidades)
        margen_pct = (ganancia_unit / int(calc_venta) * 100) if int(calc_venta) > 0 else 0.0

        m1, m2, m3 = st.columns(3)
        with m1:
            st.metric("Costo total unitario", f"${costo_total_unit:,.0f} COP")
        with m2:
            st.metric("Ganancia por unidad", f"${ganancia_unit:,.0f} COP")
        with m3:
            st.metric("Margen bruto", f"{margen_pct:.1f}%")

        st.write(f"**Ganancia estimada para {int(calc_unidades)} unidad(es):** ${ganancia_total:,.0f} COP")

    with admin_tab4:
        st.subheader("Sugerencias recibidas de clientes")
        if not st.session_state.sugerencias:
            st.info("Aún no hay sugerencias.")
        else:
            for i_sug, sug in enumerate(st.session_state.sugerencias):
                with st.container(border=True):
                    scol_info, scol_del = st.columns([5, 1])
                    with scol_info:
                        st.markdown(f"**{i_sug + 1}. {sug.get('producto', 'Producto')}**")
                        st.caption(
                            f"Contacto: {sug.get('contacto', 'Anónimo')} · Fecha: {sug.get('fecha', '')}"
                        )
                        if sug.get("detalle"):
                            st.write(sug["detalle"])
                    with scol_del:
                        if st.button("Eliminar", key=f"del_sug_{sug.get('id', i_sug)}_{i_sug}", use_container_width=True):
                            eliminar_sugerencia(i_sug)
                            st.rerun()

    with admin_tab5:
        st.subheader("Eliminar producto del catálogo")
        if not st.session_state.productos:
            st.info("No hay productos para eliminar.")
        else:
            opciones_el = [f"{i + 1}. {p['nombre']}" for i, p in enumerate(st.session_state.productos)]
            seleccion_el = st.selectbox("Producto a eliminar", opciones_el, key="sel_el_prod")
            idx_el = opciones_el.index(seleccion_el)

            if st.button("Eliminar producto permanentemente", type="primary"):
                eliminar_producto(idx_el)
                st.rerun()
