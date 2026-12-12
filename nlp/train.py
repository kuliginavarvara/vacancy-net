"""Дообучение GLiNER на вашей разметке.

Пример (Colab, GPU):
  python -m nlp.train --data data/labelstudio_all.json --out models/gliner-vacancies --epochs 10
Кривая обучения:  --frac 0.25 / 0.5 / 1.0  (поднаборы вложены друг в друга, тест один и тот же)
"""
import argparse
import json
import os
import platform
import random
import subprocess
import sys
import time

from .common import doc_to_chunks, load_label_studio


os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")      # убирает предупреждения про fork


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--splits", default="data/splits.json")
    ap.add_argument("--base", default="urchade/gliner_multi-v2.1")   # та же модель, что делала предразметку
    ap.add_argument("--out", default="models/gliner-vacancies")
    ap.add_argument("--epochs", type=int, default=10)
    ap.add_argument("--lr", type=float, default=1e-5)
    ap.add_argument("--others-lr", type=float, default=3e-5)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--frac", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--device", default="auto", help="auto | cpu | cuda (на Mac используйте cpu: mps для GLiNER в разы медленнее)")
    a = ap.parse_args()

    import torch
    import transformers
    import gliner
    from gliner import GLiNER
    from gliner.training import Trainer, TrainingArguments
    try:
        from gliner.data_processing.collator import DataCollator
    except ImportError:                      # старые версии библиотеки
        from gliner.data_processing.collator import DataCollatorWithPadding as DataCollator

    transformers.set_seed(a.seed)
    docs, _ = load_label_studio(a.data)
    by_id = {d["id"]: d for d in docs}
    ids = [i for i in json.load(open(a.splits))["train"] if i in by_id]   # только train, тест не трогаем
    random.Random(a.seed).shuffle(ids)
    ids = ids[:max(1, round(len(ids) * a.frac))]
    train = [c for i in ids for c in doc_to_chunks(by_id[i])]
    print(f"Вакансий в обучении: {len(ids)}, кусков: {len(train)}")

    if a.device == "mps":
        print("mps для GLiNER в 10 раз медленнее CPU (58 с на шаг против 5 с у Mac M-серии): использую cpu")
        a.device = "cpu"
    device = a.device if a.device != "auto" else ("cuda" if torch.cuda.is_available() else "cpu")
    model = GLiNER.from_pretrained(a.base)
    model.to(device)
    collator = DataCollator(model.config, data_processor=model.data_processor, prepare_labels=True)
    args = TrainingArguments(
        output_dir=a.out + "_ckpt", learning_rate=a.lr, others_lr=a.others_lr,
        weight_decay=0.01, others_weight_decay=0.01, lr_scheduler_type="linear", warmup_ratio=0.1,
        per_device_train_batch_size=a.batch, num_train_epochs=a.epochs, save_strategy="no",
        dataloader_num_workers=0, report_to="none", seed=a.seed, remove_unused_columns=False,
        use_cpu=(device == "cpu"),
    )
    trainer = Trainer(model=model, args=args, train_dataset=train,
                      tokenizer=model.data_processor.transformer_tokenizer, data_collator=collator)
    t0 = time.time()
    trainer.train()
    model.save_pretrained(a.out)
    info = {
        "base_model": a.base, "train_vacancies": len(ids), "train_chunks": len(train), "epochs": a.epochs,
        "lr": a.lr, "others_lr": a.others_lr, "batch": a.batch, "frac": a.frac, "seed": a.seed,
        "seconds": round(time.time() - t0), "device": device,
        "gpu": torch.cuda.get_device_name(0) if device == "cuda" else None,
        "versions": {"gliner": getattr(gliner, "__version__", "?"), "transformers": transformers.__version__,
                     "torch": torch.__version__, "python": platform.python_version()},
    }
    info["machine"] = platform.platform()
    json.dump(info, open(a.out + "/train_info.json", "w"), ensure_ascii=False, indent=1)   # для model card
    # точные версии всех библиотек этого запуска: перенесите нужные в requirements.txt
    freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True).stdout
    open(os.path.join(a.out, "requirements_freeze.txt"), "w").write(freeze)
    print(info)


if __name__ == "__main__":
    main()
