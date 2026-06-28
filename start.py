import cv2
import numpy as np
import pyautogui
import time
from ultralytics import YOLO
from PIL import ImageGrab
import keyboard
from collections import deque

class AlbionBot:
    def __init__(self):
        # Инициализация YOLO модели
        self.model = YOLO('yolo8sOPOX22.pt')  # Замените на путь к вашей обученной модели
        self.running = False
        
        # Настройки региона захвата экрана
        self.screen_region = (0, 0, 1920, 1080)  # Настройте под ваше разрешение
        
        # Пороги уверенности
        self.confidence_threshold = 0.6
        
        # Настройки атаки
        self.attack_duration = 1.5  # Длительность атаки одной цели в секундах
        self.loot_duration = 2.0  # Время на сбор лута
        self.current_target = None
        self.target_attack_start = None
        self.target_loot_start = None
        self.current_state = "SEARCHING"  # SEARCHING, ATTACKING, LOOTING
        
        # Настройки мыши
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.1
        
    def capture_screen(self):
        """Захват текущего экрана"""
        screenshot = ImageGrab.grab(bbox=self.screen_region)
        return cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)
    
    def detect_targets(self, frame):
        """Обнаружение целей с помощью YOLO"""
        results = self.model(frame, conf=self.confidence_threshold)
        targets = []
        
        for result in results:
            boxes = result.boxes
            if boxes is not None:
                for box in boxes:
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                    conf = box.conf[0].cpu().numpy()
                    cls = int(box.cls[0].cpu().numpy())
                    label = self.model.names[cls]
                    
                    # Фильтруем только нужные цели
                    if label in ['fox_alive', 'fox_dead', 'wolf_alive', 'wolf_dead']:
                        center_x = int((x1 + x2) / 2)
                        center_y = int((y1 + y2) / 2)
                        width = x2 - x1
                        height = y2 - y1
                        
                        targets.append({
                            'label': label,
                            'center': (center_x, center_y),
                            'confidence': conf,
                            'bbox': (x1, y1, x2, y2),
                            'size': width * height  # Площадь для приоритизации
                        })
        
        return targets
    
    def select_priority_target(self, targets):
        """Выбор приоритетной цели для атаки"""
        alive_targets = [t for t in targets if t['label'] in ['fox_alive', 'wolf_alive']]
        
        if not alive_targets:
            return None
        
        # Сортируем цели по размеру (большие цели имеют приоритет)
        alive_targets.sort(key=lambda x: x['size'], reverse=True)
        
        return alive_targets[0]
    
    def attack_target(self, target_pos):
        """Атака цели"""
        x, y = target_pos
        # Перемещаем мышь к цели
        pyautogui.moveTo(x, y, duration=0.2)
        time.sleep(0.1)
        # Левая кнопка мыши для атаки
        pyautogui.click(button='left')
        print(f"Атакуем цель на позиции: {target_pos}")
    
    def loot_target(self, target_pos):
        """Сбор лута с цели"""
        x, y = target_pos
        # Перемещаем мышь к цели
        pyautogui.moveTo(x, y, duration=0.2)
        time.sleep(0.1)
        # Правая кнопка мыши для сбора лута
        pyautogui.click(button='right')
        print(f"Собираем лут на позиции: {target_pos}")
        time.sleep(0.5)
    
    def process_targets(self, targets):
        """Обработка обнаруженных целей с правильной логикой"""
        current_time = time.time()
        
        # Определяем состояние
        if self.current_state == "SEARCHING":
            # Ищем живые цели для атаки
            alive_targets = [t for t in targets if t['label'] in ['fox_alive', 'wolf_alive']]
            if alive_targets:
                self.current_target = self.select_priority_target(targets)
                self.current_state = "ATTACKING"
                self.target_attack_start = current_time
                self.attack_target(self.current_target['center'])
                print(f"Начинаем атаку: {self.current_target['label']}")
                return True
        
        elif self.current_state == "ATTACKING":
            # Продолжаем атаковать текущую цель
            if current_time - self.target_attack_start > 0.5:  # Кликаем каждые 0.5 сек
                self.attack_target(self.current_target['center'])
                self.target_attack_start = current_time
            
            # Проверяем, не стала ли цель мертвой
            dead_targets = [t for t in targets if t['label'] in ['fox_dead', 'wolf_dead'] and 
                          self.calculate_distance(t['center'], self.current_target['center']) < 50]
            
            if dead_targets:
                # Цель мертва, переходим к сбору лута
                self.current_state = "LOOTING"
                self.target_loot_start = current_time
                self.loot_target(self.current_target['center'])
                print(f"Цель мертва, начинаем сбор лута")
                return True
            
            # Если время атаки истекло, но цель еще жива, продолжаем атаку
            if current_time - self.target_attack_start > self.attack_duration:
                self.target_attack_start = current_time  # Сбрасываем таймер
        
        elif self.current_state == "LOOTING":
            # Собираем лут
            if current_time - self.target_loot_start > 0.5:  # Периодически кликаем для лута
                self.loot_target(self.current_target['center'])
                self.target_loot_start = current_time
            
            # Проверяем, закончили ли мы сбор лута
            if current_time - self.target_loot_start > self.loot_duration:
                # Завершаем сбор лута и возвращаемся к поиску
                self.current_state = "SEARCHING"
                self.current_target = None
                print("Завершили сбор лута, ищем новую цель")
                return True
        
        return False
    
    def calculate_distance(self, pos1, pos2):
        """Вычисление расстояния между двумя точками"""
        return np.sqrt((pos1[0] - pos2[0])**2 + (pos1[1] - pos2[1])**2)
    
    def draw_detections(self, frame, targets):
        """Отрисовка обнаруженных целей на frame"""
        for target in targets:
            x1, y1, x2, y2 = map(int, target['bbox'])
            label = target['label']
            conf = target['confidence']
            
            # Рисуем bounding box
            color = (0, 255, 0) if 'alive' in label else (0, 0, 255)
            
            # Подсвечиваем текущую цель
            if (self.current_target and 
                self.calculate_distance(target['center'], self.current_target['center']) < 50):
                color = (255, 255, 0)  # Желтый для текущей цели
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3)
            else:
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            
            # Рисуем метку
            text = f"{label}: {conf:.2f}"
            cv2.putText(frame, text, (x1, y1 - 10), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        
        # Отображаем информацию о текущем состоянии
        status_text = f"Состояние: {self.current_state}"
        cv2.putText(frame, status_text, (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        if self.current_target:
            target_text = f"Цель: {self.current_target['label']}"
            cv2.putText(frame, target_text, (10, 60), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        return frame
    
    def run(self):
        """Основной цикл бота"""
        print("Запуск бота... Нажмите 'q' для остановки")
        print("Стратегия: Атака одной цели -> Сбор лута -> Новая цель")
        self.running = True
        
        try:
            while self.running:
                # Проверяем горячую клавишу для остановки
                if keyboard.is_pressed('q'):
                    print("Остановка бота...")
                    break
                
                # Захватываем экран
                frame = self.capture_screen()
                
                # Обнаруживаем цели
                targets = self.detect_targets(frame)
                
                # Обрабатываем цели
                if targets:
                    self.process_targets(targets)
                else:
                    # Если целей нет, сбрасываем состояние
                    if self.current_state != "SEARCHING":
                        self.current_state = "SEARCHING"
                        self.current_target = None
                        print("Целей не обнаружено, переходим в режим поиска")
                
                # Отрисовываем результаты (для отладки)
                debug_frame = self.draw_detections(frame.copy(), targets)
                cv2.imshow('Albion Bot - Последовательная атака', debug_frame)
                
                # Небольшая задержка для снижения нагрузки на CPU
                time.sleep(0.1)
                
                # Выход по нажатию 'q' в окне OpenCV
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
                    
        except Exception as e:
            print(f"Ошибка: {e}")
        finally:
            cv2.destroyAllWindows()
            self.running = False

if __name__ == "__main__":
    bot = AlbionBot()
    
    # Запуск бота
    print("Запуск Albion Bot с правильной логикой атаки...")
    print("Особенности:")
    print("  - Атака одной цели до ее смерти")
    print("  - Автоматический сбор лута после убийства")
    print("  - Только потом переход к следующей цели")
    print("Управление:")
    print("  - Нажмите 'q' для остановки бота")
    
    bot.run()