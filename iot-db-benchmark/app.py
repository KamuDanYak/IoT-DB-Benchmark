import pandas as pd
import streamlit as st

from backends import AVAILABLE
from benchmark import run_benchmark

st.set_page_config(page_title="IoT DB Benchmark", layout="wide")
st.title("Benchmark Database Cloud untuk Aplikasi IoT")
st.caption("Membandingkan AWS RDS, Google Cloud SQL, dan Azure Cosmos DB dengan data sensor simulasi.")

if "results" not in st.session_state:
    st.session_state.results = []

with st.sidebar:
    st.header("Pengaturan uji")
    chosen = st.multiselect(
        "Database yang diuji",
        list(AVAILABLE),
        default=["sqlite"],
        format_func=lambda k: AVAILABLE[k],
    )
    total = st.number_input("Jumlah record", min_value=100, max_value=100000, value=1000, step=100)
    batch = st.number_input("Ukuran batch", min_value=10, max_value=1000, value=100, step=10)
    queries = st.number_input("Jumlah query baca", min_value=10, max_value=1000, value=50, step=10)
    workers = st.number_input("Jumlah worker (concurrent)", min_value=1, max_value=50, value=5)
    run = st.button("Jalankan benchmark", type="primary")
    if st.button("Hapus semua hasil"):
        st.session_state.results = []

if run:
    if not chosen:
        st.warning("Pilih minimal satu database.")
    for key in chosen:
        with st.spinner(f"Menguji {AVAILABLE[key]} ..."):
            try:
                result = run_benchmark(key, int(total), int(batch), int(queries), int(workers))
                st.session_state.results.append(result)
            except Exception as e:
                st.error(f"{AVAILABLE[key]} gagal diuji: {e}")

if st.session_state.results:
    df = pd.DataFrame(st.session_state.results)
    st.subheader("Tabel hasil")
    st.dataframe(df, width="stretch")
    st.download_button(
        "Unduh hasil (CSV)",
        df.to_csv(index=False).encode("utf-8"),
        "hasil_benchmark.csv",
        "text/csv",
    )

    latest = df.groupby("Platform", as_index=True).last()
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Throughput tulis (record/detik)")
        st.bar_chart(latest[["Tulis (record/detik)", "Concurrent (record/detik)"]])
    with col2:
        st.subheader("Latency baca (ms)")
        st.bar_chart(latest[["Latency baca rata-rata (ms)", "Latency baca p95 (ms)"]])
    st.subheader("Latency agregasi (ms)")
    st.bar_chart(latest[["Latency agregasi rata-rata (ms)"]])
else:
    st.info("Pilih database di sidebar lalu klik 'Jalankan benchmark'.")