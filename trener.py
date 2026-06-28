from ultralytics import YOLO

# Загружаем модель (предобученную)
# v9-s (small), v9-m (medium), v9-l (large) – выбирай по мощности GPU
model = YOLO("best.pt")  

# Запуск обучения
results = model.train(
    data="data.yml",  # путь к yml файлу
    epochs=10,               # количество эпох (подбирай)
    imgsz=960,                # размер изображений
    batch=16,                 # размер батча
    device=-1,                 # GPU (0) или CPU (-1)
    workers=4,                # количество потоков загрузки
    project="runs/train",     # папка для результатов
    name="albion_yolo9"       # название эксперимента
)