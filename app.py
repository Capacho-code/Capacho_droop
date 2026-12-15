import base64
import json
from pathlib import Path
import urllib.parse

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


def editar_producto(indice: int, datos_actualizados: dict) -> tuple[bool, str]:
    if 0 <= indice < len(st.session_state.productos):
        st.session_state.productos[indice] = datos_actualizados
        nombre_ed = datos_actualizados.get("nombre", "producto")
        return persistir_catalogo(
            st.session_state.productos,
            f"Editar producto: {nombre_ed}",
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


def buscador_en_vivo(productos: list[dict], valor_inicial: str, clave_admin: str) -> None:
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
    clave_json = json.dumps(clave_admin, ensure_ascii=False)

    html = f"""
    <div style="font-family: sans-serif; position: relative;">
        <div style="display: flex; gap: 8px; align-items: center;">
            <input
                id="live-search-input"
                type="text"
                value={inicial_json}
                placeholder="Buscar producto..."
                autocomplete="off"
                autocorrect="off"
                autocapitalize="off"
                spellcheck="false"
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
        const claveAdmin = ({clave_json} || "").trim().toLowerCase();
        const input = document.getElementById("live-search-input");
        const clearBtn = document.getElementById("live-clear-btn");
        const box = document.getElementById("live-suggestions");

        function esClaveSecreta(texto) {{
            const raw = (texto || "").trim().toLowerCase();
            if (!claveAdmin || !raw) return false;
            return raw === claveAdmin;
        }}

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
            const raw = input.value;
            const q = raw.trim().toLowerCase();

            // Si coincide exactamente con la clave de admin, no mostrar sugerencias ni coincidencia
            if (!q || esClaveSecreta(raw)) {{
                box.style.display = "none";
                box.innerHTML = "";
                return;
            }}

            const matches = productos.filter(p =>
                p.nombre.toLowerCase().includes(q) ||
                p.categoria.toLowerCase().includes(q)
            ).slice(0, 5);

            if (matches.length === 0) {{
                box.style.display = "none";
                box.innerHTML = "";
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

# Validar si el usuario escribió la clave de administrador en el buscador
if CLAVE_ADMIN and query_q.strip() == CLAVE_ADMIN:
    st.session_state.es_admin = True
    st.query_params.clear()
    st.rerun()

nombre_tienda = "Capacho droop"
whatsapp_num = "573128754385"

st.title(nombre_tienda)
st.caption("Catálogo disponible con pedido directo por WhatsApp.")

st.markdown("**Buscar producto**")
productos = st.session_state.productos
buscador_en_vivo(productos, "", CLAVE_ADMIN)

if query_q.strip() and query_q.strip() != CLAVE_ADMIN:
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

    admin_tab1, admin_tab2, admin_tab3, admin_tab4 = st.tabs(
        [
            "➕ Agregar Producto",
            "✏️ Editar Producto",
            "🧮 Calculadora de Margen",
            "🗑️ Eliminar Producto",
        ]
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
        st.subheader("Editar producto existente")
        if not st.session_state.productos:
            st.info("No hay productos en el catálogo para editar.")
        else:
            opciones_ed = [
                f"{i + 1}. {p['nombre']}" for i, p in enumerate(st.session_state.productos)
            ]
            seleccion_ed = st.selectbox("Selecciona el producto a editar", opciones_ed)
            idx_ed = opciones_ed.index(seleccion_ed)
            prod_ed = st.session_state.productos[idx_ed]

            with st.form("form_editar_producto_admin"):
                ed_nombre = st.text_input(
                    "Nombre del producto *", value=str(prod_ed.get("nombre", ""))
                )
                ed_categoria = st.text_input(
                    "Categoría", value=str(prod_ed.get("categoria", "General"))
                )

                ec1, ec2, ec3 = st.columns(3)
                with ec1:
                    ed_precio = st.number_input(
                        "Precio de venta (COP) *",
                        min_value=0,
                        value=int(prod_ed.get("precio_venta", 0)),
                        step=1000,
                    )
                with ec2:
                    ed_costo = st.number_input(
                        "Costo proveedor (COP)",
                        min_value=0,
                        value=int(prod_ed.get("costo_proveedor", 0)),
                        step=1000,
                    )
                with ec3:
                    ed_flete = st.number_input(
                        "Flete estimado (COP)",
                        min_value=0,
                        value=int(prod_ed.get("flete", 0)),
                        step=1000,
                    )

                ed_imagen = st.text_input(
                    "URL de la imagen del producto",
                    value=str(prod_ed.get("imagen", "")),
                )
                ed_desc = st.text_area(
                    "Descripción del producto",
                    value=str(prod_ed.get("descripcion", "")),
                    height=110,
                )

                guardar_ed_btn = st.form_submit_button("Guardar cambios")

            if guardar_ed_btn:
                if not ed_nombre.strip():
                    st.info("El producto necesita un nombre.")
                else:
                    actualizado = {
                        "nombre": ed_nombre.strip(),
                        "categoria": ed_categoria.strip() or "General",
                        "precio_venta": int(ed_precio),
                        "costo_proveedor": int(ed_costo),
                        "flete": int(ed_flete),
                        "descripcion": ed_desc.strip()
                        or "Producto disponible bajo pedido.",
                        "imagen": ed_imagen.strip(),
                    }
                    ok, msg = editar_producto(idx_ed, actualizado)
                    if ok:
                        st.success(f"Cambios guardados en '{actualizado['nombre']}'.")
                    else:
                        st.info(f"Actualizado en sesión local. Detalle GitHub: {msg}")
                    st.rerun()

    with admin_tab3:
        st.subheader("Calculadora de Margen y Ganancia")
        usar_catalogo = st.checkbox("Cargar valores desde un producto del catálogo", value=True)

        base_costo = 52000
        base_flete = 14000
        base_venta = 95000

        if usar_catalogo and st.session_state.productos:
            opciones_calc = [
                f"{i + 1}. {p['nombre']}" for i, p in enumerate(st.session_state.productos)
            ]
            sel_calc = st.selectbox("Producto de referencia", opciones_calc, key="sel_calc_prod")
            prod_calc = st.session_state.productos[opciones_calc.index(sel_calc)]
            base_costo = int(prod_calc.get("costo_proveedor", 0))
            base_flete = int(prod_calc.get("flete", 0))
            base_venta = int(prod_calc.get("precio_venta", 0))

        cc1, cc2, cc3, cc4 = st.columns(4)
        with cc1:
            calc_costo = st.number_input(
                "Costo proveedor (COP)", min_value=0, value=base_costo, step=1000, key="calc_costo"
            )
        with cc2:
            calc_flete = st.number_input(
                "Flete por unidad (COP)", min_value=0, value=base_flete, step=1000, key="calc_flete"
            )
        with cc3:
            calc_venta = st.number_input(
                "Precio de venta (COP)", min_value=0, value=base_venta, step=1000, key="calc_venta"
            )
        with cc4:
            calc_unidades = st.number_input(
                "Unidades estimadas", min_value=1, value=1, step=1, key="calc_unidades"
            )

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
        st.subheader("Eliminar producto del catálogo")
        if not st.session_state.productos:
            st.info("No hay productos para eliminar.")
        else:
            opciones_el = [
                f"{i + 1}. {p['nombre']}" for i, p in enumerate(st.session_state.productos)
            ]
            seleccion_el = st.selectbox("Selecciona el producto a eliminar", opciones_el, key="sel_el_prod")
            idx_el = opciones_el.index(seleccion_el)

            if st.button("Eliminar producto permanentemente", type="primary"):
                ok, msg = eliminar_producto(idx_el)
                if ok:
                    st.success("Producto eliminado y sincronizado con GitHub.")
                else:
                    st.info(f"Eliminado en la sesión actual. Detalle GitHub: {msg}")
                st.rerun()
