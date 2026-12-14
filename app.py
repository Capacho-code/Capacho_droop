import base64
from difflib import SequenceMatcher
import json
from pathlib import Path
import urllib.parse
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
CLAVE_ADMIN_DEFAULT = "capacho2026"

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


def cargar_productos() -> list[dict]:
    if CATALOGO_PATH.exists():
        try:
            data = json.loads(CATALOGO_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list) and len(data) > 0:
                for item in data:
                    item.setdefault("imagen", "")
                    item.setdefault("categoria", "General")
                    item.setdefault("descripcion", "Producto disponible bajo pedido.")
                    item.setdefault("precio_venta", 0)
                    item.setdefault("costo_proveedor", 0)
                    item.setdefault("flete", 0)
                return data
        except Exception:
            pass
    CATALOGO_PATH.write_text(
        json.dumps(PRODUCTOS_BASE, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return [dict(p) for p in PRODUCTOS_BASE]


def guardar_productos(lista: list[dict]) -> None:
    CATALOGO_PATH.write_text(
        json.dumps(lista, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def eliminar_producto(indice: int) -> None:
    if 0 <= indice < len(st.session_state.productos):
        st.session_state.productos.pop(indice)
        guardar_productos(st.session_state.productos)


def archivo_a_data_uri(uploaded_file) -> str:
    raw = uploaded_file.getvalue()
    mime = uploaded_file.type or "image/jpeg"
    b64 = base64.b64encode(raw).decode("utf-8")
    return f"data:{mime};base64,{b64}"


def render_imagen_producto(imagen: str, nombre: str) -> None:
    src = (imagen or "").strip()
    if src:
        st.markdown(
            f'<div class="card-img-box"><img src="{src}" alt="{nombre}"/></div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div class="card-img-box"><span>Sin foto aún</span></div>',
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
                box.innerHTML = `<div style="padding: 10px 14px; font-size: 13px; color: #9ca3af;">Sin coincidencias directas para "${{input.value}}"</div>`;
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
            if clave_ingresada == CLAVE_ADMIN_DEFAULT:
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

# Zona privada: solo visible cuando entras con tu clave de admin
if st.session_state.es_admin:
    st.divider()
    st.header("Panel privado — Capacho droop")
    admin_tab1, admin_tab2, admin_tab3 = st.tabs(
        ["➕ Agregar Producto", "🧮 Calculadora de Margen", "🗑️ Eliminar Producto"]
    )

    with admin_tab1:
        st.subheader("Nuevo producto")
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
                "URL de la imagen del producto (recomendado)",
                placeholder="https://...",
            )
            archivo_img = st.file_uploader(
                "O sube una imagen desde tu dispositivo",
                type=["png", "jpg", "jpeg", "webp"],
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
                imagen_final = url_img.strip()
                if not imagen_final and archivo_img is not None:
                    imagen_final = archivo_a_data_uri(archivo_img)

                nuevo_prod = {
                    "nombre": nombre_prod.strip(),
                    "categoria": categoria_prod.strip() or "General",
                    "precio_venta": int(precio_prod),
                    "costo_proveedor": int(costo_prod),
                    "flete": int(flete_prod),
                    "descripcion": desc_prod.strip()
                    or "Producto disponible bajo pedido.",
                    "imagen": imagen_final,
                }
                st.session_state.productos.append(nuevo_prod)
                guardar_productos(st.session_state.productos)
                st.success(f"Listo, compa: se agregó '{nuevo_prod['nombre']}'.")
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
                        eliminar_producto(idx)
                        st.success(f"Se eliminó '{prod['nombre']}'.")
                        st.rerun()
