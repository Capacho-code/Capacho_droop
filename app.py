import json
from pathlib import Path
import urllib.parse
import streamlit as st

st.set_page_config(
    page_title="Capacho droop | Vitrina y Calculadora",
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
    },
    {
        "nombre": "Proteína Whey 2 lb",
        "categoria": "Suplementos / Fitness",
        "precio_venta": 165000,
        "costo_proveedor": 105000,
        "flete": 16000,
        "descripcion": "Suplemento proteico en polvo para apoyo post-entrenamiento.",
    },
]


def cargar_productos() -> list[dict]:
    if CATALOGO_PATH.exists():
        try:
            data = json.loads(CATALOGO_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list) and len(data) > 0:
                return data
        except Exception:
            pass
    CATALOGO_PATH.write_text(
        json.dumps(PRODUCTOS_BASE, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return list(PRODUCTOS_BASE)


def guardar_productos(lista: list[dict]) -> None:
    CATALOGO_PATH.write_text(
        json.dumps(lista, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


if "productos" not in st.session_state:
    st.session_state.productos = cargar_productos()

st.title("Capacho droop")
st.caption("Vitrina de productos, alta rápida de catálogo y calculadora de margen.")

with st.sidebar:
    st.header("Configuración de tu tienda")
    nombre_tienda = st.text_input("Nombre de la tienda", value="Capacho droop")
    whatsapp_num = st.text_input(
        "WhatsApp de ventas (con código país)",
        value="573128754385",
    )
    url_tienda = st.text_input("URL de tienda / enlace (opcional)", value="")

tab1, tab2, tab3 = st.tabs(
    ["🛍️ Vitrina", "➕ Agregar Producto", "🧮 Calculadora de Margen"]
)

with tab1:
    st.subheader(f"Catálogo — {nombre_tienda}")
    if url_tienda.strip():
        st.markdown(f"**Enlace de tienda:** [{url_tienda.strip()}]({url_tienda.strip()})")

    productos = st.session_state.productos
    if not productos:
        st.info("Aún no tienes productos en la vitrina. Usa la pestaña 'Agregar Producto'.")
    else:
        cols = st.columns(3)
        for idx, prod in enumerate(productos):
            with cols[idx % 3]:
                st.markdown(f"### {prod['nombre']}")
                st.write(f"**Categoría:** {prod['categoria']}")
                st.write(prod["descripcion"])
                st.markdown(f"**Precio:** ${prod['precio_venta']:,.0f} COP")

                mensaje = (
                    f"Hola, vi '{prod['nombre']}' (${prod['precio_venta']:,.0f} COP) "
                    f"en {nombre_tienda} y quiero más información."
                )
                wa_url = (
                    f"https://wa.me/{whatsapp_num.strip()}?text={urllib.parse.quote(mensaje)}"
                )
                st.link_button("Pedir por WhatsApp", wa_url, use_container_width=True)

with tab2:
    st.subheader("Agregar un nuevo producto al catálogo")
    with st.form("form_nuevo_producto", clear_on_submit=True):
        nombre_prod = st.text_input("Nombre del producto *")
        categoria_prod = st.text_input(
            "Categoría", value="Suplementos / Fitness"
        )
        col1, col2, col3 = st.columns(3)
        with col1:
            precio_prod = st.number_input(
                "Precio de venta (COP)", min_value=0, value=90000, step=1000
            )
        with col2:
            costo_prod = st.number_input(
                "Costo proveedor (COP)", min_value=0, value=50000, step=1000
            )
        with col3:
            flete_prod = st.number_input(
                "Flete estimado (COP)", min_value=0, value=14000, step=1000
            )
        desc_prod = st.text_area(
            "Descripción corta",
            placeholder="Ej. Presentación, uso recomendado o detalle clave...",
        )
        enviado = st.form_submit_button("Guardar producto en el catálogo")

    if enviado:
        if not nombre_prod.strip():
            st.info("Escribe un nombre para el producto antes de guardarlo.")
        else:
            nuevo = {
                "nombre": nombre_prod.strip(),
                "categoria": categoria_prod.strip() or "General",
                "precio_venta": int(precio_prod),
                "costo_proveedor": int(costo_prod),
                "flete": int(flete_prod),
                "descripcion": desc_prod.strip()
                or "Producto disponible bajo pedido.",
            }
            st.session_state.productos.append(nuevo)
            guardar_productos(st.session_state.productos)
            st.success(f"Listo, compa: '{nuevo['nombre']}' se agregó al catálogo.")

with tab3:
    st.subheader("Simulador de ganancia por unidad")
    opciones_nombres = ["Manual / Personalizado"] + [
        p["nombre"] for p in st.session_state.productos
    ]
    seleccion = st.selectbox("Cargar datos de un producto del catálogo", opciones_nombres)

    base_precio, base_costo, base_flete = 95000, 50000, 15000
    if seleccion != "Manual / Personalizado":
        encontrado = next(
            (p for p in st.session_state.productos if p["nombre"] == seleccion), None
        )
        if encontrado:
            base_precio = int(encontrado["precio_venta"])
            base_costo = int(encontrado["costo_proveedor"])
            base_flete = int(encontrado["flete"])

    col_a, col_b = st.columns(2)
    with col_a:
        precio_venta = st.number_input(
            "Precio de venta al cliente (COP)",
            min_value=0,
            value=base_precio,
            step=1000,
        )
        costo_prod = st.number_input(
            "Costo del producto con proveedor (COP)",
            min_value=0,
            value=base_costo,
            step=1000,
        )
        flete = st.number_input(
            "Costo de envío / flete (COP)",
            min_value=0,
            value=base_flete,
            step=1000,
        )
    with col_b:
        pauta_por_venta = st.number_input(
            "Costo estimado de anuncios por venta (COP)",
            min_value=0,
            value=12000,
            step=1000,
        )
        reserva_novedades = st.number_input(
            "Colchón por devoluciones / novedades (COP)",
            min_value=0,
            value=3000,
            step=500,
        )

    margen_bruto = precio_venta - costo_prod - flete
    ganancia_neta = margen_bruto - pauta_por_venta - reserva_novedades
    pct_margen = (ganancia_neta / precio_venta * 100) if precio_venta > 0 else 0.0

    st.divider()
    m1, m2, m3 = st.columns(3)
    m1.metric("Margen antes de pauta/novedades", f"${margen_bruto:,.0f} COP")
    m2.metric("Ganancia neta estimada", f"${ganancia_neta:,.0f} COP")
    m3.metric("Margen neto (%)", f"{pct_margen:.1f}%")

    if ganancia_neta <= 0:
        st.info(
            "Con estos números la ganancia neta está en cero o es negativa; sube el precio de venta o ajusta flete/pauta."
        )
