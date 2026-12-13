"""Local bilingual Streamlit demonstration. Synthetic catalog only."""
from pathlib import Path
import json
import csv
import time

import streamlit as st
from product_matching import __version__
from product_matching.dataset import load_catalog
from product_matching.embeddings import DEFAULT_MODEL, OllamaEmbeddings, EmbeddingError
from product_matching.matcher import Matcher
from product_matching.i18n import translate_reason

ROOT=Path(__file__).resolve().parent
st.set_page_config(page_title="Product Matching Lab",page_icon="🔎",layout="wide")
lang=st.sidebar.radio("Idioma / Language",["es","en"],format_func=lambda x: "Español" if x=="es" else "English",key="lang",horizontal=True)
def tr(es,en):
    return es if lang=="es" else en
labels={"lexical_rules":tr("Léxica + reglas (sin IA)","Lexical + rules (no AI)"),"exact":tr("Código exacto","Exact SKU"),"lexical":tr("Léxica (sin reglas)","Lexical (no rules)"),"semantic":tr("Semántica (Ollama)","Semantic (Ollama)"),"hybrid":tr("Híbrida (Ollama + reglas)","Hybrid (Ollama + rules)")}
st.sidebar.caption(tr("Catálogo en español · ejecución local · v"+__version__,"Spanish catalog · local execution · v"+__version__))
st.title("Product Matching Lab")
st.caption(tr("Identificación de productos con evidencia · IA y reglas técnicas","Evidence-based product retrieval · AI and technical rules"))

@st.cache_resource
def offline_catalog():
    products=load_catalog(ROOT/"datasets/catalog.csv")
    return products,Matcher(products)

catalog,offline=offline_catalog()
tabs=st.tabs([tr("Buscar productos","Product search"),tr("Resultados del benchmark","Benchmark results"),tr("Metodología","Methodology"),tr("Desafío realista","Realistic challenge")])
with tabs[0]:
    st.subheader(tr("Requerimiento del cliente","Customer request"))
    col1,col2=st.columns([2,1])
    sample_options=[
        "térmico marca Voltara de dos polos, 16 amperios, curva C",
        "rulimán marca Rotavia ref 6205 sellado goma holgura C3",
        "portátil marca Bytevia con 16 GB de RAM disco 1 TB display 15,6 pulgadas",
        "conductor marca Cablera 2,5 mm² rojo cobre PVC",
        "perno marca Fixora diámetro 8 mm largo 40 mm acero",
        "interruptor bipolar marca Voltara 16 A",
        "térmico marca ZetaNoCatalogo de dos polos 16 A curva C",
        "conductor marca Cobrevia 1 ; 5 mm² verde cobre XLPE",
        "INT-0067",
    ]
    with col1:
        sample=st.selectbox(tr("Ejemplos","Examples (Spanish)"),sample_options,key="sample")
        if st.session_state.get("_sample")!=sample:
            st.session_state["_sample"]=sample
            st.session_state["request_text"]=sample
        query=st.text_area(tr("Descripción","Description (Spanish)"),key="request_text",height=100,max_chars=2000)
    with col2:
        method=st.selectbox(tr("Método","Method"),list(labels),format_func=labels.get,key="method")
        st.metric(tr("Referencias disponibles","Catalog references"),f"{len(catalog):,}")
        if method in ("semantic","hybrid"):
            st.caption(tr(f"Modelo local: {DEFAULT_MODEL}. La primera indexación puede tardar varios minutos.",f"Local model: {DEFAULT_MODEL}. First indexing may take several minutes."))
    if st.button(tr("Buscar","Search"),type="primary",disabled=not query.strip(),key="search"):
        try:
            matcher=offline
            index_seconds=cache_hit=None
            if method in ("semantic","hybrid"):
                adapter=OllamaEmbeddings()
                bar=st.progress(0,text=tr("Preparando índice vectorial local...","Preparing local vector index..."))
                i0=time.perf_counter()
                vectors,cache_hit=adapter.cached_index([p.description for p in catalog],ROOT/".cache",lambda a,b:bar.progress(a/b,text=f"{a:,}/{b:,}"))
                bar.empty()
                index_seconds=time.perf_counter()-i0
                matcher=Matcher(catalog,adapter,vectors)
            query_start=time.perf_counter()
            result=matcher.match(query,method)
            st.session_state["result_v02"]=(result,query,1000*(time.perf_counter()-query_start),index_seconds,cache_hit)
        except (EmbeddingError,ValueError,OSError) as exc:
            st.session_state.pop("result_v02",None)
            st.error(tr("No se pudo completar la consulta. Verifica Ollama y el modelo local.","Could not complete the query. Check Ollama and the local model."))
            st.code(str(exc))
    if "result_v02" in st.session_state:
        result,previous,ms,idx,hit=st.session_state["result_v02"]
        if previous!=query or result.method!=method:
            st.info(tr("La consulta o el método cambiaron. Pulsa Buscar para actualizar.","Query or method changed. Press Search to refresh."))
        else:
            messages={"match":tr("Candidato propuesto","Proposed candidate"),"review":tr("Revisión necesaria","Review required"),"no_match":tr("Sin coincidencia","No match")}
            cols=st.columns(3)
            cols[0].metric(tr("Resultado","Result"),messages[result.status])
            cols[1].metric("SKU",result.selected_sku or "—")
            cols[2].metric(tr("Tiempo de consulta","Query time"),f"{ms:.1f} ms")
            if idx is not None:
                state=tr("caché reutilizada","cache reused") if hit else tr("generado por Ollama","generated by Ollama")
                st.caption(tr(f"Índice: {idx:.2f} s ({state}). Excluido del tiempo de consulta.",f"Index: {idx:.2f} s ({state}). Excluded from query time."))
            explain=translate_reason(result.explanation,lang)
            baseline=result.method in ("lexical","semantic")
            if baseline:
                st.warning(explain)
            elif result.status=="match":
                st.success(explain)
            elif result.status=="review":
                st.warning(explain)
            else:
                st.info(explain)
            for note in result.notes:
                st.warning(translate_reason(note,lang))
            if result.candidates:
                st.subheader(tr("Candidatos","Candidates"))
                rows=[]
                for c in result.candidates:
                    selected=result.selected_sku==c.product.sku
                    state=(tr("⚠ Propuesto sin validar","⚠ Unvalidated proposal") if baseline else tr("✓ Propuesto","✓ Proposed")) if selected else (tr("• Sin conflicto extraído","• No extracted conflict") if c.compatible else tr("✕ Descartado","✕ Rejected"))
                    if selected and not c.compatible:
                        state=tr("✕ Propuesto con conflicto","✕ Conflicting proposal")
                    rows.append({"SKU":c.product.sku,tr("Producto","Product"):c.product.description,tr("Estado","Status"):state,tr("Puntuación","Score"):round(c.score,4),tr("Validación","Validation"):"; ".join(translate_reason(x,lang) for x in c.reasons) or tr("Sin conflicto extraído","No extracted conflict")})
                st.dataframe(rows,hide_index=True,use_container_width=True)
            st.caption(tr("Puntuaciones de ranking, no probabilidades. Verifica las especificaciones antes de utilizar una referencia.","Ranking scores, not probabilities. Verify specifications before using a reference."))
            st.download_button(tr("Exportar JSON","Export JSON"),data=json.dumps({"lab_version":__version__,"query":previous,"method":result.method,"status":result.status,"selected_sku":result.selected_sku,"notes":result.notes,"candidates":[{"sku":c.product.sku,"score":c.score,"conflicts":c.reasons} for c in result.candidates]},ensure_ascii=False,indent=2),file_name="match.json",mime="application/json")

with tabs[1]:
    st.subheader(tr("Comparación reproducible","Reproducible comparison"))
    sources=[
        ("local-v03-test.json",tr("0.3.0 · Tu benchmark (test)","0.3.0 · Your benchmark (test)")),
        ("local-v03-challenge.json",tr("0.3.0 · Tu benchmark (casos nuevos)","0.3.0 · Your benchmark (challenge)")),
        ("v02-real-test.json",tr("0.2.0 · Benchmark real histórico","0.2.0 · Historical real benchmark")),
        ("v02-real-challenge.json",tr("0.2.0 · Desafío real histórico","0.2.0 · Historical real challenge")),
        ("local-v02-test.json",tr("0.2.0 · Tu benchmark (test)","0.2.0 · Your benchmark (test)")),
        ("local-v02-challenge.json",tr("0.2.0 · Tu benchmark (casos nuevos)","0.2.0 · Your benchmark (challenge)")),
        ("offline-v02-test.json",tr("0.2.0 · Offline (test)","0.2.0 · Offline (test)")),
        ("offline-v02-challenge.json",tr("0.2.0 · Offline (casos nuevos)","0.2.0 · Offline (challenge)")),
        ("v01-real-test.json",tr("0.1.0 · Benchmark real histórico","0.1.0 · Historical real benchmark")),
        ("v01-offline-test.json",tr("0.1.0 · Offline histórico","0.1.0 · Historical offline benchmark")),
    ]
    choices={name:label for name,label in sources if (ROOT/"benchmarks"/name).exists()}
    choice=st.selectbox(tr("Informe","Report"),list(choices),format_func=choices.get,key="report")
    if choice:
        report=json.loads((ROOT/"benchmarks"/choice).read_text(encoding="utf-8"))
        cols=st.columns(3)
        cols[0].metric(tr("Productos","Products"),f"{report['catalog_size']:,}")
        cols[1].metric(tr("Solicitudes","Requests"),f"{report['request_count']:,}")
        cols[2].metric(tr("Métodos","Methods"),len(report["methods"]))
        inference=tr("Ollama local real","Real local Ollama") if report["embedding_inference"]=="real local Ollama" else tr("Sin inferencia","No inference")
        st.caption(f"{inference} · {report['split']} · Python {report['python']}")
        rows=[]
        method_col=tr("Método","Method")
        acc=tr("Acierto total (%)","All-case accuracy (%)")
        recall=tr("Recuperación @8 (%)","Candidate recall @8 (%)")
        for name,d in report["methods"].items():
            fmt=lambda k:round(100*d[k],2) if d.get(k) is not None else None
            rows.append({method_col:labels.get(name,name),acc:fmt("accuracy_all"),recall:fmt("candidate_recall_at_8"),
                tr("Precisión aceptadas (%)","Accepted precision (%)"):fmt("precision_accepted"),
                tr("Cobertura (%)","Coverage (%)"):fmt("coverage"),
                tr("Conflictos aceptados","Detected conflicts accepted"):d.get("unsafe_accepts",0),
                tr("Mediana decisión (ms)","Median decision (ms)"):round(d["median_decision_ms"],3)})
        st.bar_chart(rows,x=method_col,y=[acc,recall])
        st.dataframe(rows,hide_index=True,use_container_width=True)
        if report.get("query_embedding_seconds") is not None:
            c=st.columns(2)
            c[0].metric(tr("Embeddings originales (s)","Raw embeddings (s)"),f"{report['query_embedding_seconds']:.2f}")
            if "canonical_embedding_seconds" in report:
                c[1].metric(tr("Embeddings canónicos (s)","Canonical embeddings (s)"),f"{report['canonical_embedding_seconds']:.2f}")
        st.caption(tr("Datos sintéticos. Acierto y recuperación @8 utilizan denominadores distintos. Los tiempos de decisión excluyen embeddings.","Synthetic data. All-case accuracy and recall @8 use different denominators. Decision latency excludes embeddings."))
    st.info(tr("Ejecuta BENCHMARK.ps1 -Semantic -Split test para repetir los casos originales o -Split challenge para los 45 casos.","Run BENCHMARK.ps1 -Semantic -Split test to rerun the original cases or -Split challenge for 45 cases."))

with tabs[2]:
    st.subheader(tr("Qué mide este laboratorio","What this lab measures"))
    st.write(tr("El motor combina código, palabras y embeddings. El método híbrido incorpora una segunda descripción canónica construida solo con atributos extraídos. Las reglas conservan la decisión: un SKU único compatible o revisión.","The engine combines SKU, words and embeddings. Hybrid adds a canonical description constructed only from extracted attributes. Rules retain the decision: a unique compatible SKU or review."))
    st.markdown(tr("**Limitaciones:** los datos son sintéticos, las gramáticas son conocidas y el prototipo no valida equivalencias técnicas reales. Reparar un separador decimal es una hipótesis explícita que requiere confirmación humana.","**Limitations:** synthetic data, known grammars, and no real engineering-equivalence validation. Repairing a decimal separator is an explicit assumption requiring human confirmation."))
    st.write(tr("El modelo solo participa en Semántica e Híbrida. No se simulan respuestas cuando Ollama falla.","The model is used only for Semantic and Hybrid. No simulated responses if Ollama fails."))


with tabs[3]:
    st.subheader(tr("Recuperación de candidatos y decisiones","Candidate retrieval and decisions"))
    st.write(tr("100 consultas sintéticas redactadas manualmente. Las etiquetas se fijaron antes de ejecutar la evaluación.","100 manually authored synthetic queries. Labels were frozen before running the benchmark."))
    realistic_sources={
        "local-v03-realistic":tr("Tu benchmark local","Your local benchmark"),
        "v03-real-realistic":tr("Benchmark real incluido · v0.3.0","Bundled real benchmark · v0.3.0"),
        "offline-v03-realistic":tr("Referencia offline (sin IA)","Offline baseline (no AI)")
    }
    choices=[p for p in realistic_sources if (ROOT/"benchmarks"/(p+".json")).exists()]
    if choices:
        prefix=st.selectbox(tr("Informe del desafío","Challenge report"),choices,format_func=realistic_sources.get,key="realistic_report")
        d=json.loads((ROOT/"benchmarks"/(prefix+".json")).read_text(encoding="utf-8"))
        cols=st.columns(3)
        cols[0].metric(tr("Identificación única","Unique match"),d["expected_status_counts"]["match"])
        cols[1].metric(tr("Ambiguas","Ambiguous"),d["expected_status_counts"]["review"])
        cols[2].metric(tr("No disponibles","Unavailable"),d["expected_status_counts"]["no_match"])
        st.caption(tr("La recuperación se mide solo sobre 80 consultas que tienen algún producto compatible; no autoriza una compra.","Retrieval is measured only on 80 queries with relevant catalog entries; it does not authorize a purchase."))
        names={"word":tr("Palabras","Words"),"char3":tr("Trigramas de caracteres","Character trigrams"),"text_fusion":tr("Fusión textual","Text fusion"),"semantic":tr("Semántica","Semantic"),"retrieval_hybrid":tr("Fusión textual + IA","Text + AI fusion"),
               "lexical_rules":tr("Léxica + reglas","Lexical + rules"),"hybrid":tr("Híbrida + reglas","Hybrid + rules")}
        method_col=tr("Método","Method")
        coverage_rows=[]
        for m,v in d["ranking"].items():
            coverage_rows.append({method_col:names.get(m,m),"Hit@1 (%)":round(v["hit_at_1"]*100,2),"Hit@5 (%)":round(v["hit_at_5"]*100,2),"Hit@10 (%)":round(v["hit_at_10"]*100,2),"MRR@10":round(v["mrr_at_10"],4),tr("Recobrado del conjunto @10 (%)","Set recall@10 (%)"):round(v["set_recall_at_10"]*100,2)})
        st.bar_chart(coverage_rows,x=method_col,y=["Hit@1 (%)","Hit@5 (%)","Hit@10 (%)"])
        st.dataframe(coverage_rows,hide_index=True,use_container_width=True)
        st.caption(tr("Hit@K: al menos una referencia relevante en los K primeros. MRR: posición del primer acierto (recíproca).","Hit@K: at least one relevant reference in top K. MRR: reciprocal rank of first hit."))
        st.subheader(tr("Decisión automática (sin cambiar las reglas)","Automatic decision (unchanged rules)"))
        decision_rows=[{method_col:names.get(m,m),tr("Decisiones correctas","Correct decisions"):v["correct"],tr("Propuestas correctas","Correct proposals"):v["correct_accepts"],tr("Propuestas incorrectas","Incorrect proposals"):v["incorrect_accepts"],tr("Revisiones correctas","Correct reviews"):v["correct_reviews"],tr("Ausencias correctas","Correct absences"):v["correct_no_matches"]} for m,v in d["decisions"].items()]
        st.dataframe(decision_rows,hide_index=True,use_container_width=True)
        csv_path=ROOT/"benchmarks"/(prefix+".csv")
        if csv_path.exists():
            with csv_path.open(encoding="utf-8",newline="") as f:
                details=list(csv.DictReader(f))
            by_id={r["id"]:r["text"] for r in details}
            if by_id:
                st.subheader(tr("Inspeccionar una consulta","Inspect a query"))
                qid=st.selectbox(tr("Caso","Case"),list(by_id),format_func=lambda x:f"{x}: {by_id[x]}",key="realistic_case")
                ranks=[r for r in details if r["id"]==qid and r["kind"]=="ranking"]
                if ranks:
                    method=st.selectbox(tr("Recuperación","Retrieval"),[r["method"] for r in ranks],format_func=lambda x:names.get(x,x),key="realistic_method")
                    selected=next(r for r in ranks if r["method"]==method)
                    gold=set(json.loads(selected["gold_skus"]))
                    index={p.sku:p.description for p in catalog}
                    st.caption(tr(f"Referencias relevantes en catálogo: {len(gold)}",f"Relevant catalog references: {len(gold)}"))
                    st.dataframe([{tr("Posición","Rank"):i+1,"SKU":sku,tr("Producto","Product"):index.get(sku,sku),tr("Relevante según etiqueta","Relevant by label"):sku in gold} for i,sku in enumerate(json.loads(selected["top10"]))],hide_index=True,use_container_width=True)
                st.download_button(tr("Descargar detalle CSV","Download CSV details"),data=csv_path.read_bytes(),file_name=csv_path.name,mime="text/csv")
    st.info(tr("Ejecuta BENCHMARK.ps1 -Semantic -Split realistic para comparar los cinco métodos de recuperación con Ollama real.","Run BENCHMARK.ps1 -Semantic -Split realistic to compare all five retrieval methods with real Ollama."))
