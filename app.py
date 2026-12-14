import json
from pathlib import Path
import urllib.parse
import base64
import requests
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="Capacho droop",
    page_icon="🛒",
    layout="wide",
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
            width: 100%;
            height: 210px;
            border-radius: 10px;
            overflow: hidden;
            background: rgba(128, 128, 128, 0.12);
            display: flex;
            align-items: center;
            justify-content: center;
            margin-bottom: 10px;
        }
        .card-img-box img {
            width: 100%;
            height: 100%;
            object-fit: cover;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

CATALOGO_PATH = Path("productos.json")

PRODUCTOS_BASE = [
    {
        "nombre": "Creatina Monohidratada 300g",
        "categoria": "Suplementos / Fitness",
        "precio_venta": 95000,
        "costo_proveedor": 52000,
        "flete": 14000,
        "descripcion": "Presentación de 300g para rutinas de fuerza y rendimiento.",
        "imagen": "",
    },
    {
        "nombre": "Proteína Whey 2 lb",
        "categoria": "Suplementos / Fitness",
        "precio_venta": 165000,
        "costo_proveedor": 105000,
        "flete": 16000,
        "descripcion": "Suplemento proteico en polvo para apoyo post-entrenamiento.",
        "imagen": "",
    },
]


def get_secret(key: str, default: str = "") -> str:
    try:
        val = st.secrets.get(key, default)
        return str(val).strip() if val is not None else default
    except Exception:
        return default


GITHUB_TOKEN = get_secret("GITHUB_TOKEN", "")
GITHUB_REPO = get_secret("GITHUB_REPO", "")
GITHUB_FILE = get_secret("GITHUB_FILE", "productos.json")
GITHUB_BRANCH = get_secret("GITHUB_BRANCH", "main")
CLAVE_ADMIN = get_secret("CLAVE_ADMIN", "capacho2026")


def normalizar_lista(data) -> list[dict]:
    if not isinstance(data, list):
        return []
    limpia = []
    for item in data:
        if isinstance(item, dict):
            fila = dict(item)
            fila.setdefault("nombre", "Producto")
            fila.setdefault("imagen", "")
            fila.setdefault("categoria", "General")
            fila.setdefault("descripcion", "Producto disponible bajo pedido.")
            fila.setdefault("precio_venta", 0)
            fila.setdefault("costo_proveedor", 0)
            fila.setdefault("flete", 0)
            limpia.append(fila)
    return limpia


def github_headers() -> dict:
    return {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def cargar_desde_github() -> tuple[list[dict] | None, str | None]:
    if not (GITHUB_TOKEN and GITHUB_REPO):
        return None, None
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_FILE}"
    params = {"ref": GITHUB_BRANCH}
    resp = requests.get(url, headers=github_headers(), params=params, timeout=15)
    if resp.status_code == 200:
        payload = resp.json()
        sha = payload.get("sha")
        contenido_b64 = payload.get("content", "")
        texto = base64.b64decode(contenido_b64).decode("utf-8")
        data = normalizar_lista(json.loads(texto))
        return data, sha
    if resp.status_code == 404:
        return [], None
    raise RuntimeError(f"Error leyendo GitHub ({resp.status_code}): {resp.text}")


def guardar_en_github(lista: list[dict], mensaje_commit: str) -> tuple[bool, str]:
    if not (GITHUB_TOKEN and GITHUB_REPO):
        return False, "Falta configurar GITHUB_TOKEN o GITHUB_REPO en Streamlit Secrets."

    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_FILE}"
    params = {"ref": GITHUB_BRANCH}
    sha_actual = None

    get_resp = requests.get(url, headers=github_headers(), params=params, timeout=15)
    if get_resp.status_code == 200:
        sha_actual = get_resp.json().get("sha")
    elif get_resp.status_code not in (200, 404):
        return False, f"No se pudo consultar el archivo en GitHub ({get_resp.status_code})."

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
        nuevo_sha = put_resp.json().get("content", {}).get("sha")
        if nuevo_sha:
            st.session_state.github_sha = nuevo_sha
        return True, "Guardado permanente en GitHub."
    return False, f"Error al escribir en GitHub ({put_resp.status_code}): {put_resp.text}"


def cargar_productos() -> list[dict]:
    try:
        data_gh, sha_gh = cargar_desde_github()
        if data_gh is not None:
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


def persistir_catalogo(lista: list[dict], mensaje_commit: str) -> tuple[bool, str]:
    CATALOGO_PATH.write_text(
        json.dumps(lista, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    ok, msg = guardar_en_github(lista, mensaje_commit)
    return ok, msg


def eliminar_producto(indice: int) -> tuple[bool, str]:
    if 0 <= indice < len(st.session_state.productos):
        eliminado = st.session_state.productos.pop(indice)
        nombre_el = eliminado.get("nombre", "producto")
        return persistir_catalogo(
            st.session_state.productos,
            f"Eliminar producto: {nombre_el}",
        )
    return False, "Índice inválido."


def render_imagen_producto(imagen: str, nombre: str) -> None:
    src = (imagen or "").strip()
    if src:
        st.markdown(
            f'<div class="card-img-box"><img src="{src}" alt="{nombre}"/></div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div class="card-img-box"><span>Sin foto</span></div>',
            unsafe_allow_html=True,
        )


def buscador_en_vivo(productos: list[dict], valor_inicial: str) -> None:
    items_json = json.dumps(
        [
            {
                "nombre": str(p.get("nombre", "")),
                "categoria": str(p.get("categoria", "")),
                "precio": f"${int(p.get('precio_venta', 0)):,.0f} COP",
            }
            for p in productos
        ],
        ensure_ascii=False,
    )
    inicial_json = json.dumps(valor_inicial, ensure_ascii=False)

    html = f"""
    <div style="font-family: sans-serif; position: relative;">
        <div style="display: flex; gap: 8px; align-items: center;">
            <input
                id="live-search-input"
                type="text"
                value={inicial_json}
                placeholder="Escribe mientras buscas (ej. creatina, proteína, fitness)..."
                autocomplete="off"
                style="
                    flex: 1;
                    padding: 10px 14px;
                    font-size: 15px;
                    border-radius: 8px;
                    border: 1px solid #4b5563;
                    background: #1f2937;
                    color: #f9fafb;
                    outline: none;
                "
            />
            <button
                id="live-clear-btn"
                type="button"
                style="
                    padding: 10px 14px;
                    font-size: 14px;
                    border-radius: 8px;
                    border: 1px solid #4b5563;
                    background: #374151;
                    color: #f9fafb;
                    cursor: pointer;
                "
            >Limpiar</button>
        </div>
        <div
            id="live-suggestions"
            style="
                margin-top: 6px;
                border-radius: 8px;
                border: 1px solid #374151;
                background: #111827;
                color: #f9fafb;
                display: none;
                overflow: hidden;
            "
        ></div>
    </div>

    <script>
        const productos = {items_json};
        const input = document.getElementById("live-search-input");
        const clearBtn = document.getElementById("live-clear-btn");
        const box = document.getElementById("live-suggestions");

        function aplicarFiltro(valor) {{
            const url = new URL(window.parent.location.href);
            const limpio = (valor || "").trim();
            if (limpio) {{
                url.searchParams.set("q", limpio);
            }} else {{
                url.searchParams.delete("q");
            }}
            window.parent.location.assign(url.toString());
        }}

        function renderSugerencias() {{
            const q = input.value.trim().toLowerCase();
            if (!q) {{
                box.style.display = "none";
                box.innerHTML = "";
                return;
            }}

            const matches = productos.filter(p =>
                p.nombre.toLowerCase().includes(q) ||
                p.categoria.toLowerCase().includes(q)
            ).slice(0, 5);

            if (matches.length === 0) {{
                box.style.display = "block";
                box.innerHTML = `<div style="padding: 10px 14px; font-size: 13px; color: #9ca3af;">Sin coincidencias para "${{input.value}}"</div>`;
                return;
            }}

            box.style.display = "block";
            box.innerHTML = matches.map(m => `
                <div
                    class="sug-item"
                    data-val="${{m.nombre.replace(/"/g, "&quot;")}}"
                    style="
                        padding: 10px 14px;
                        display: flex;
                        justify-content: space-between;
                        align-items: center;
                        cursor: pointer;
                        border-bottom: 1px solid #1f2937;
                        font-size: 14px;
                    "
                    onmouseover="this.style.background='#1f2937'"
                    onmouseout="this.style.background='transparent'"
                >
                    <span>🔎 <strong>${{m.nombre}}</strong> <small style="color:#9ca3af;">(${{m.categoria}})</small></span>
                    <span style="color:#60a5fa; font-weight:600;">${{m.precio}}</span>
                </div>
            `).join("");

            document.querySelectorAll(".sug-item").forEach(el => {{
                el.addEventListener("click", () => {{
                    const chosen = el.getAttribute("data-val");
                    input.value = chosen;
                    aplicarFiltro(chosen);
                }});
            }});
        }}

        input.addEventListener("input", renderSugerencias);
        input.addEventListener("keydown", (e) => {{
            if (e.key === "Enter") {{
                e.preventDefault();
                aplicarFiltro(input.value);
            }}
        }});
        clearBtn.addEventListener("click", () => {{
            input.value = "";
            renderSugerencias();
            aplicarFiltro("");
        }});

        if (input.value.trim()) {{
            renderSugerencias();
        }}
    </script>
    """
    components.html(html, height=235)


if "productos" not in st.session_state:
    st.session_state.productos = cargar_productos()
if "es_admin" not in st.session_state:
    st.session_state.es_admin = False
if "sync_aviso" not in st.session_state:
    st.session_state.sync_aviso = ""

query_q = st.query_params.get("q", "")
if isinstance(query_q, list):
    query_q = query_q[0] if query_q else ""

nombre_tienda = "Capacho droop"
whatsapp_num = "573128754385"

with st.sidebar:
    st.header("Acceso dueño")
    if not st.session_state.es_admin:
        clave_ingresada = st.text_input(
            "Clave de administración",
            type="password",
            placeholder="Escribe tu clave",
        )
        if st.button("Entrar a modo admin", use_container_width=True):
            if clave_ingresada == CLAVE_ADMIN:
                st.session_state.es_admin = True
                st.rerun()
            else:
                st.info("Clave incorrecta.")
    else:
        st.success("Modo admin activo")
        if st.button("Salir de modo admin", use_container_width=True):
            st.session_state.es_admin = False
            st.rerun()

st.title(nombre_tienda)
st.caption("Catálogo disponible con pedido directo por WhatsApp.")

st.markdown("**Buscar producto**")
productos = st.session_state.productos
buscador_en_vivo(productos, query_q)

if query_q.strip():
    q = query_q.strip().lower()
    productos_filtrados = [
        p
        for p in productos
        if q in str(p.get("nombre", "")).lower()
        or q in str(p.get("categoria", "")).lower()
        or q in str(p.get("descripcion", "")).lower()
    ]
else:
    productos_filtrados = productos

st.subheader("Productos")
if not productos_filtrados:
    st.info("No encontramos productos con esa búsqueda.")
else:
    cols = st.columns(3)
    for idx, prod in enumerate(productos_filtrados):
        with cols[idx % 3]:
            render_imagen_producto(prod.get("imagen", ""), prod["nombre"])
            st.markdown(f"### {prod['nombre']}")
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

# Panel privado solo visible para el dueño autenticado
if st.session_state.es_admin:
    st.divider()
    st.header("Panel privado — Capacho droop")

    if not (GITHUB_TOKEN and GITHUB_REPO):
        st.info(
            "Para guardar cambios permanentes en productos.json dentro de GitHub, configura GITHUB_TOKEN y GITHUB_REPO en Streamlit Secrets."
        )
    elif st.session_state.sync_aviso:
        st.info(st.session_state.sync_aviso)

    admin_tab1, admin_tab2, admin_tab3 = st.tabs(
        ["➕ Agregar Producto", "🧮 Calculadora de Margen", "🗑️ Eliminar Producto"]
    )

    with admin_tab1:
        st.subheader("Nuevo producto (se guarda directo en productos.json)")
        with st.form("form_nuevo_producto_admin", clear_on_submit=True):
            nombre_prod = st.text_input("Nombre del producto *")
            categoria_prod = st.text_input("Categoría", value="Suplementos / Fitness")

            c1, c2, c3 = st.columns(3)
            with c1:
                precio_prod = st.number_input(
                    "Precio de venta (COP) *",
                    min_value=0,
                    value=95000,
                    step=1000,
                )
            with c2:
                costo_prod = st.number_input(
                    "Costo proveedor (COP)",
                    min_value=0,
                    value=50000,
                    step=1000,
                )
            with c3:
                flete_prod = st.number_input(
                    "Flete estimado (COP)",
                    min_value=0,
                    value=14000,
                    step=1000,
                )

            url_img = st.text_input(
                "URL de la imagen del producto",
                placeholder="https://...",
            )
            desc_prod = st.text_area(
                "Descripción",
                placeholder="Detalles, presentación o beneficio principal...",
            )

            guardar_btn = st.form_submit_button("Guardar producto")

        if guardar_btn:
            if not nombre_prod.strip():
                st.info("Ponle un nombre al producto antes de guardarlo.")
            else:
                nuevo_prod = {
                    "nombre": nombre_prod.strip(),
                    "categoria": categoria_prod.strip() or "General",
                    "precio_venta": int(precio_prod),
                    "costo_proveedor": int(costo_prod),
                    "flete": int(flete_prod),
                    "descripcion": desc_prod.strip()
                    or "Producto disponible bajo pedido.",
                    "imagen": url_img.strip(),
                }
                st.session_state.productos.append(nuevo_prod)
                ok, msg = persistir_catalogo(
                    st.session_state.productos,
                    f"Agregar producto: {nuevo_prod['nombre']}",
                )
                if ok:
                    st.success(f"Listo, compa: '{nuevo_prod['nombre']}' quedó guardado en GitHub.")
                else:
                    st.info(f"Se agregó en la sesión actual, pero revisa el guardado en GitHub: {msg}")
                st.rerun()

    with admin_tab2:
        st.subheader("Calculadora de margen")
        opciones = ["Manual"] + [p["nombre"] for p in st.session_state.productos]
        elegido = st.selectbox("Cargar producto", opciones)

        p_base, c_base, f_base = 95000, 50000, 15000
        if elegido != "Manual":
            prod_sel = next(
                (p for p in st.session_state.productos if p["nombre"] == elegido), None
            )
            if prod_sel:
                p_base = int(prod_sel.get("precio_venta", 95000))
                c_base = int(prod_sel.get("costo_proveedor", 50000))
                f_base = int(prod_sel.get("flete", 15000))

        col_a, col_b = st.columns(2)
        with col_a:
            precio_v = st.number_input(
                "Precio de venta (COP)", min_value=0, value=p_base, step=1000
            )
            costo_p = st.number_input(
                "Costo proveedor (COP)", min_value=0, value=c_base, step=1000
            )
            flete_v = st.number_input(
                "Flete / envío (COP)", min_value=0, value=f_base, step=1000
            )
        with col_b:
            pauta_v = st.number_input(
                "Anuncios por venta (COP)", min_value=0, value=12000, step=1000
            )
            novedades_v = st.number_input(
                "Colchón novedades / devoluciones (COP)",
                min_value=0,
                value=3000,
                step=500,
            )

        margen_bruto = precio_v - costo_p - flete_v
        ganancia_neta = margen_bruto - pauta_v - novedades_v
        pct = (ganancia_neta / precio_v * 100) if precio_v > 0 else 0.0

        m1, m2, m3 = st.columns(3)
        m1.metric("Margen antes de pauta/novedades", f"${margen_bruto:,.0f} COP")
        m2.metric("Ganancia neta estimada", f"${ganancia_neta:,.0f} COP")
        m3.metric("Margen neto (%)", f"{pct:.1f}%")

        if ganancia_neta <= 0:
            st.info(
                "Con estos valores la ganancia neta está en cero o es negativa; ajusta precio, flete o pauta."
            )

    with admin_tab3:
        st.subheader("Eliminar producto del catálogo")
        if not st.session_state.productos:
            st.info("No hay productos guardados para eliminar.")
        else:
            for idx, prod in enumerate(st.session_state.productos):
                col_info, col_btn = st.columns([4, 1])
                with col_info:
                    st.write(
                        f"**{prod['nombre']}** — {prod['categoria']} "
                        f"(${int(prod['precio_venta']):,.0f} COP)"
                    )
                with col_btn:
                    if st.button("Eliminar", key=f"del_prod_{idx}", use_container_width=True):
                        ok, msg = eliminar_producto(idx)
                        if ok:
                            st.success(f"Se eliminó '{prod['nombre']}' de productos.json.")
                        else:
                            st.info(f"Se quitó de la lista, pero revisa GitHub: {msg}")
                        st.rerun()
