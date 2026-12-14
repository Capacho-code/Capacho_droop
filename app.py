import base64
from difflib import SequenceMatcher
import json
from pathlib import Path
import urllib.parse
import streamlit as st

st.set_page_config(
    page_title="Capacho droop",
    page_icon="🛒",
    layout="wide",
)

# Estilo limpio sin bordes rojos en inputs activos o avisos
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


def obtener_sugerencias(consulta: str, productos: list[dict], limite: int = 5) -> list[dict]:
    q = consulta.strip().lower()
    if not q or not productos:
        return []

    coincidencias_directas = []
    similares = []

    for prod in productos:
        nombre = str(prod.get("nombre", ""))
        categoria = str(prod.get("categoria", ""))
        descripcion = str(prod.get("descripcion", ""))
        nombre_l = nombre.lower()
        texto_l = f"{nombre} {categoria} {descripcion}".lower()

        if q in texto_l:
            prioridad = 0 if q in nombre_l else 1
            coincidencias_directas.append((prioridad, nombre))
        else:
            ratio_nombre = SequenceMatcher(None, q, nombre_l).ratio()
            palabras = nombre_l.split() + categoria.lower().split()
            ratio_palabras = max(
                [SequenceMatcher(None, q, p).ratio() for p in palabras],
                default=0.0,
            )
            score = max(ratio_nombre, ratio_palabras)
            if score >= 0.45:
                similares.append((score, nombre))

    coincidencias_directas.sort(key=lambda x: (x[0], x[1]))
    similares.sort(key=lambda x: (-x[0], x[1]))

    nombres_ordenados = []
    vistos = set()
    for _, nom in coincidencias_directas + similares:
        if nom not in vistos:
            vistos.add(nom)
            nombres_ordenados.append(nom)
        if len(nombres_ordenados) >= limite:
            break

    mapa_prod = {str(p.get("nombre", "")): p for p in productos}
    return [mapa_prod[n] for n in nombres_ordenados if n in mapa_prod]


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


if "productos" not in st.session_state:
    st.session_state.productos = cargar_productos()
if "es_admin" not in st.session_state:
    st.session_state.es_admin = False
if "busqueda_texto" not in st.session_state:
    st.session_state.busqueda_texto = ""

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

# Barra de búsqueda visible para todos
col_busq, col_limpiar = st.columns([5, 1])
with col_busq:
    busqueda = st.text_input(
        "Buscar producto",
        key="busqueda_texto",
        placeholder="Escribe el nombre o categoría (ej. creatina, proteína, fitness)...",
    )
with col_limpiar:
    st.write("")
    st.write("")
    if st.session_state.busqueda_texto.strip():
        if st.button("Limpiar", use_container_width=True):
            st.session_state.busqueda_texto = ""
            st.rerun()

productos = st.session_state.productos
sugerencias = obtener_sugerencias(busqueda, productos, limite=5)

# Sugerencias tipo autocompletado cuando el usuario escribe
if busqueda.strip():
    if sugerencias:
        st.caption("Posibilidades en el catálogo (toca una para filtrar exacto):")
        sug_cols = st.columns(min(len(sugerencias), 3))
        for i, sug in enumerate(sugerencias):
            with sug_cols[i % len(sug_cols)]:
                etiqueta = f"🔎 {sug['nombre']} — ${int(sug['precio_venta']):,.0f}"
                if st.button(etiqueta, key=f"sug_{i}_{sug['nombre']}", use_container_width=True):
                    st.session_state.busqueda_texto = sug["nombre"]
                    st.rerun()

if busqueda.strip():
    q = busqueda.strip().lower()
    productos_filtrados = [
        p
        for p in productos
        if q in str(p.get("nombre", "")).lower()
        or q in str(p.get("categoria", "")).lower()
        or q in str(p.get("descripcion", "")).lower()
    ]
    if not productos_filtrados and sugerencias:
        productos_filtrados = sugerencias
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
