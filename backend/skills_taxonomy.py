"""Группы навыков для сайта: какой навык к какой группе относится и как он подписан на экране.

Ключ (первое значение в паре) это нормализованное название навыка, которое возвращает normalize_skill().
Подпись (второе значение) это то, что видит пользователь. Меняйте подписи и состав групп здесь,
остальной код трогать не нужно. Навыки, которых тут нет, попадают в группу «Другое» (по частоте).
parent: навык-«родитель» группы (показывается жирным слева), остальные идут справа от него.
"""

GROUPS = [
    {"id": "python", "title": "Python и библиотеки", "parent": ("python", "Python"), "items": [
        ("pytorch", "PyTorch"), ("pandas", "Pandas"), ("scikit-learn", "Scikit-learn"), ("numpy", "NumPy"),
        ("tensorflow", "TensorFlow"), ("xgboost", "XGBoost"), ("catboost", "CatBoost"), ("scipy", "SciPy"),
        ("keras", "Keras"), ("lightgbm", "LightGBM"), ("matplotlib", "Matplotlib"), ("jupyter", "Jupyter"),
        ("flask", "Flask"), ("fastapi", "FastAPI"), ("django", "Django"), ("plotly", "Plotly"),
        ("seaborn", "Seaborn"), ("opencv", "OpenCV"), ("jax", "JAX"), ("gensim", "Gensim"),
        ("prophet", "Prophet"), ("shap", "SHAP"), ("statsmodels", "Statsmodels"), ("huggingface", "Hugging Face"),
        ("polars", "Polars"), ("nltk", "NLTK"), ("pytorch lightning", "PyTorch Lightning"),
        ("natasha", "Natasha"), ("pymorphy", "pymorphy"), ("mxnet", "MXNet"), ("psycopg2", "psycopg2")]},
    {"id": "ml", "title": "Направления ML / AI", "parent": ("ml", "ML"), "items": [
        ("nlp", "NLP"), ("deep learning", "Deep Learning"), ("llm", "LLM"), ("computer vision", "Computer Vision"),
        ("transformers", "Transformers"), ("recsys", "RecSys"), ("rag", "RAG"), ("ai", "AI"), ("bert", "BERT"),
        ("gpt", "GPT"), ("chatgpt", "ChatGPT"), ("rnn", "RNN"), ("lstm", "LSTM"), ("cnn", "CNN"), ("gan", "GAN"),
        ("yolo", "YOLO"), ("reinforcement learning", "Reinforcement Learning"), ("rlhf", "RLHF"),
        ("automl", "AutoML"), ("uplift", "Uplift"), ("time series", "Time Series"), ("fine-tuning", "Fine-tuning"),
        ("lora", "LoRA"), ("langchain", "LangChain"), ("sota", "SOTA"), ("ner", "NER"), ("ocr", "OCR"),
        ("object detection", "Object Detection"), ("super resolution", "Super Resolution"),
        ("style transfer", "Style Transfer"), ("boosting", "Boosting"), ("gradient boosting", "Gradient Boosting"),
        ("random forest", "Random Forest"), ("dbscan", "DBSCAN"), ("genai", "GenAI"),
        ("langgraph", "LangGraph"), ("neural networks", "Neural Networks")]},
    {"id": "analytics", "title": "Аналитика и эксперименты", "parent": None, "items": [
        ("a/b testing", "A/B testing"), ("ad-hoc", "Ad-hoc"), ("eda", "EDA"), ("data-driven", "Data-driven")]},
    {"id": "db", "title": "Базы данных и хранилища", "parent": ("sql", "SQL"), "items": [
        ("postgresql", "PostgreSQL"), ("clickhouse", "ClickHouse"), ("greenplum", "Greenplum"), ("ms sql", "MS SQL"),
        ("oracle", "Oracle"), ("redis", "Redis"), ("dwh", "DWH"), ("mysql", "MySQL"), ("mongodb", "MongoDB"),
        ("cassandra", "Cassandra"), ("hbase", "HBase"), ("elasticsearch", "Elasticsearch"), ("nosql", "NoSQL"),
        ("pl/sql", "PL/SQL"), ("olap", "OLAP"), ("oltp", "OLTP"), ("data lake", "Data Lake"), ("mpp", "MPP"),
        ("lakehouse", "Lakehouse")]},
    {"id": "bigdata", "title": "Big Data и инженерия данных", "parent": ("big data", "Big Data"), "items": [
        ("airflow", "Airflow"), ("spark", "Spark"), ("hadoop", "Hadoop"), ("pyspark", "PySpark"), ("hive", "Hive"),
        ("kafka", "Kafka"), ("etl", "ETL"), ("elt", "ELT"), ("hdfs", "HDFS"), ("impala", "Impala"), ("yarn", "YARN"),
        ("s3", "S3"), ("presto", "Presto"), ("rabbitmq", "RabbitMQ"), ("mapreduce", "MapReduce"),
        ("spark sql", "Spark SQL"), ("spark ml", "Spark ML"), ("hue", "Hue"), ("dbt", "dbt")]},
    {"id": "infra", "title": "Инфраструктура и MLOps", "parent": ("mlops", "MLOps"), "items": [
        ("docker", "Docker"), ("git", "Git"), ("linux", "Linux"), ("kubernetes", "Kubernetes"), ("mlflow", "MLflow"),
        ("ci/cd", "CI/CD"), ("bash", "Bash"), ("grafana", "Grafana"), ("gitlab", "GitLab"),
        ("prometheus", "Prometheus"), ("dvc", "DVC"), ("devops", "DevOps"), ("onnx", "ONNX"), ("jenkins", "Jenkins"),
        ("kubeflow", "Kubeflow"), ("tensorrt", "TensorRT"), ("ansible", "Ansible"), ("bitbucket", "Bitbucket"),
        ("openshift", "OpenShift"), ("aws", "AWS"), ("azure", "Azure"), ("cuda", "CUDA"), ("unix", "Unix"),
        ("windows", "Windows"), ("ubuntu", "Ubuntu"), ("redhat", "Red Hat"), ("github", "GitHub"),
        ("triton inference server", "Triton Inference Server"), ("teamcity", "TeamCity"), ("nexus", "Nexus"),
        ("jupyterhub", "JupyterHub"), ("online inference", "Online inference")]},
    {"id": "dev", "title": "Разработка и API", "parent": None, "items": [
        ("api", "API"), ("rest api", "REST API"), ("web api", "Web API"), ("grpc", "gRPC"), ("ооп", "ООП"),
        ("solid", "SOLID"), ("system design", "System design"), ("json", "JSON")]},
    {"id": "bi", "title": "BI и визуализация", "parent": ("bi", "BI"), "items": [
        ("power bi", "Power BI"), ("tableau", "Tableau"), ("superset", "Superset"), ("metabase", "Metabase"),
        ("excel", "Excel")]},
    {"id": "lang", "title": "Другие языки", "parent": None, "items": [
        ("scala", "Scala"), ("c++", "C++"), ("go", "Go"), ("java", "Java"), ("r", "R"), ("c#", "C#")]},
    {"id": "team", "title": "Процессы и инструменты команды", "parent": None, "items": [
        ("jira", "Jira"), ("confluence", "Confluence"), ("scrum", "Scrum"), ("kanban", "Kanban")]},
]

CONDITIONS = [   # шесть категорий условий: тег в базе, подпись на экране
    ("remote", "Удалёнка"),
    ("dms", "ДМС / страхование"),
    ("mortgage", "Ипотека / кредит"),
    ("benefits", "Льготы"),
    ("discount", "Скидки"),
    ("sport", "Спортзал"),
]

LABELS = {}          # ключ навыка -> подпись
GROUP_OF = {}        # ключ навыка -> id группы
for _g in GROUPS:
    for _k, _l in ([_g["parent"]] if _g["parent"] else []) + _g["items"]:
        LABELS[_k] = _l
        GROUP_OF[_k] = _g["id"]
COND_LABELS = dict(CONDITIONS)
