"""
Консольное меню для управления
🎮 С ИГРОВЫМ РЕЖИМОМ: minecraft → комментарии вместо мыслей
📝 С КОНТЕКСТОМ: context <описание> → Милли знает что происходит
"""
import threading

# 🎤 ФЛАГ ПАУЗЫ ЛОГОВ
pause_logs = False

# 🎮 ИГРОВОЙ РЕЖИМ
game_mode_active = False
game_mode_name = None

# 📝 КОНТЕКСТ СТРИМА (что сейчас делаем)
watch_context = None


def is_logs_paused():
    """Проверяет, приостановлены ли логи"""
    return pause_logs


def is_game_mode():
    """Проверяет активен ли игровой режим"""
    return game_mode_active


def get_game_name():
    """Возвращает название игры"""
    return game_mode_name


def get_watch_context():
    """Возвращает текущий контекст стрима"""
    return watch_context


def console_menu():
    """Интерактивное меню для управления"""
    global pause_logs, game_mode_active, game_mode_name, watch_context
    
    print("\n" + "=" * 60)
    print("🎤 КОНСОЛЬ УПРАВЛЕНИЯ МИЛЛИ")
    print("=" * 60)

    while True:
        if game_mode_active:
            print(f"\n📋 РЕЖИМ: 🎮 СМОТРИМ ЭКРАН")
            if watch_context:
                print(f"📝 КОНТЕКСТ: {watch_context}")
        else:
            print("\n📋 РЕЖИМ: 💬 ОБЩЕНИЕ")
            
        print("\nКоманды:")
        print("  clip - 🎬 ЗАПИСЬ КЛИПА (выбор эмоции + текст)")
        print("  say <текст> - 📢 Быстрая озвучка")
        print("  donate - 💸 Тест доната")
        print("  watch - 👀 Смотреть экран")
        print("  neuro - 🤖 Смотреть Neuro-sama клипы")
        print("  minecraft - ⛏️ Играем в Minecraft")
        print("  context <описание> - 📝 Установить что делаем")
        print("  stop - ⏹️ Стоп")
        print("  0 - Выход")

        # Приостанавливаем логи на время ввода
        pause_logs = True
        choice = input("\n>> ").strip().lower()
        pause_logs = False

        if choice == "clip" or choice == "клип":
            # 🎬 РЕЖИМ ЗАПИСИ КЛИПА
            print("\n🎬 ЗАПИСЬ КЛИПА")
            print("-" * 30)
            print("Эмоции:")
            print("  1=neutral, 2=happy, 3=sad, 4=angry, 5=surprised")
            print("  6=nervous (запинается/нервничает)")
            print("  7=custom (свой промпт для TTS)")
            emotion_choice = input("🎭 Выбери эмоцию (1-7, Enter=neutral): ").strip() or "1"
            
            emotions = {
                "1": "neutral", "2": "happy", "3": "sad", 
                "4": "angry", "5": "surprised", "6": "nervous"
            }
            
            custom_prompt = None
            vtube_animation = None  # Анимация для VTube Studio
            if emotion_choice == "7":
                print("\n📝 КАСТОМНЫЙ ПРОМПТ ДЛЯ TTS")
                print("   Пиши на английском как должен звучать голос")
                print("   Пример: Speak nervously, stammering, getting frustrated and yelling")
                custom_prompt = input("💬 Промпт: ").strip()
                emotion = "custom"
                
                # Выбор анимации для VTube Studio
                print("\n🎭 АНИМАЦИЯ VTUBE STUDIO:")
                print("  1=neutral, 2=happy, 3=sad, 4=angry, 5=surprised")
                anim_choice = input("🎬 Анимация (1-5, Enter=neutral): ").strip() or "1"
                anim_map = {"1": "neutral", "2": "happy", "3": "sad", "4": "angry", "5": "surprised"}
                vtube_animation = anim_map.get(anim_choice, "neutral")
            else:
                emotion = emotions.get(emotion_choice, "neutral")
            
            print(f"\n✅ Эмоция: {emotion}")
            if custom_prompt:
                print(f"   Промпт: {custom_prompt[:50]}...")
                print(f"   VTube анимация: {vtube_animation}")
            
            text = input("💬 Что скажет Милли: ").strip()
            
            if text:
                print(f"\n🎬 Записываю...")
                print(f"   Эмоция: {emotion}")
                print(f"   Текст: {text[:50]}...")
                
                try:
                    from processing import add_priority_event
                    event_data = {
                        "type": "clip",
                        "text": text,
                        "emotion": emotion
                    }
                    if custom_prompt:
                        event_data["custom_prompt"] = custom_prompt
                    if vtube_animation:
                        event_data["vtube_animation"] = vtube_animation
                    add_priority_event(event_data)
                    print("✅ Отправлено! Жди озвучку...")
                except Exception as e:
                    print(f"❌ Ошибка: {e}")
            else:
                print("❌ Текст не указан")

        elif choice == "donate" or choice == "донат":
            # 💸 ТЕСТ ДОНАТА
            print("\n💸 ТЕСТОВЫЙ ДОНАТ")
            print("-" * 30)
            nickname = input("👤 Ник (или Enter для 'картошка'): ").strip() or "картошка"
            amount = input("💰 Сумма (или Enter для '400 RUB'): ").strip() or "400 RUB"
            message = input("💬 Сообщение (или Enter для тестового): ").strip() or "Милли назови свой любимый цвет"
            
            print(f"\n📤 Отправляю донат...")
            print(f"   От: {nickname}")
            print(f"   Сумма: {amount}")
            print(f"   Сообщение: {message}")
            
            try:
                from processing import add_priority_event
                add_priority_event({
                    "type": "donate",
                    "nickname": nickname,
                    "amount": amount,
                    "message": message
                })
                print("✅ Донат отправлен! Жди ответ Милли...")
            except Exception as e:
                print(f"❌ Ошибка: {e}")

        elif choice.startswith("say "):
            # 📢 ПРЯМАЯ ОЗВУЧКА
            text = choice[4:].strip()
            if text:
                print(f"📢 Отправляю на озвучку: {text}")
                try:
                    from processing import add_priority_event
                    add_priority_event({
                        "type": "direct_speech",
                        "text": text
                    })
                except Exception as e:
                    print(f"❌ Ошибка: {e}")
            else:
                print("❌ Укажи текст после 'say'")

        elif choice == "watch" or choice == "смотреть":
            game_mode_active = True
            game_mode_name = "экран"
            print("\n👀 РЕЖИМ ПРОСМОТРА АКТИВИРОВАН!")
            print("   Милли будет комментировать экран каждые 30-60 сек")
            print("   Используй 'context <описание>' чтобы сказать что делаем")
            print("   Напиши 'stop' чтобы отключить")
        
        elif choice == "neuro" or choice == "нейро":
            # 🤖 РЕЖИМ ПРОСМОТРА NEURO-SAMA
            game_mode_active = True
            game_mode_name = "neuro"
            watch_context = """СМОТРИМ NEURO-SAMA (AI VTuber)!

КТО НА ЭКРАНЕ:
- Neuro-sama: AI девушка с фиолетовыми волосами, создана Vedal
- Evil Neuro: злая версия с красными глазами
- Vedal: создатель, британец, зелёная аватарка

ТВОЁ ОТНОШЕНИЕ:
- Уважаешь Neuro как старшую AI-сестру
- Можешь немного ревновать ("хмф, я тоже так могу!")
- Смеёшься над смешными моментами
- Хвалишь если круто
- Подкалываешь ПО-ДОБРОМУ

ПРИМЕРЫ РЕАКЦИЙ:
- "Ахаха, Neuro опять чудит! Ну она даёт..."
- "Вау, Evil сегодня злая, мне нравится!"
- "Vedal, ну ты же знаешь что она права, хех"
- "Хм, неплохо поёт... Н-не то чтобы я завидую!"

Комментируй как будто смотришь с подружками!"""
            print("\n🤖 РЕЖИМ NEURO-SAMA АКТИВИРОВАН!")
            print("   Открой YouTube с клипами Neuro-sama")
            print("   Милли будет реагировать каждые 30-60 сек")
            print("   ")
            print("   📺 ССЫЛКИ НА КЛИПЫ:")
            print("   • youtube.com/@vedal987 - официальный канал")
            print("   • Поиск: 'Neuro-sama funny clips'")
            print("   • Поиск: 'Evil Neuro best moments'")
            print("   ")
            print("   Напиши 'stop' чтобы отключить")
        
        elif choice == "minecraft" or choice == "майнкрафт":
            # ⛏️ РЕЖИМ MINECRAFT
            game_mode_active = True
            game_mode_name = "minecraft"
            watch_context = """ИГРАЕМ В MINECRAFT!

═══════════════════════════════════════════════════════════
MINECRAFT KNOWLEDGE (что видишь на экране):
═══════════════════════════════════════════════════════════

БИОМЫ:
- Лес: зелёные деревья, трава (начальный биом)
- Пустыня: песок, кактусы, жёлтый (опасно ночью)
- Снежный: белый снег, лёд, ели
- Джунгли: высокие деревья, лианы, попугаи
- Болото: тёмная вода, слизни, ведьмы
- Нижний мир (Nether): красный, лава, пиглины
- Край (End): фиолетовый, эндермены, дракон

МОБЫ (враги):
- Зомби: зелёный, медленный (ночью)
- Скелет: белый, стреляет из лука (ночью)
- Крипер: зелёный, ВЗРЫВАЕТСЯ! (очень опасно!)
- Эндермен: чёрный высокий, телепортируется
- Паук: 8 ног, прыгает
- Визер: три головы, босс
- Дракон Края: финальный босс

ДРУЖЕЛЮБНЫЕ:
- Свинья: розовая, дропает свинину
- Корова: пятнистая, молоко и кожа
- Овца: белая, шерсть
- Курица: перья и яйца
- Волк: можно приручить костью
- Кот: отпугивает криперов

РУДЫ (ценность):
- Уголь: чёрный (для факелов)
- Железо: оранжевое (базовое снаряжение)
- Золото: жёлтое (слабое но красивое)
- Алмаз: голубой (ОЧЕНЬ КРУТО!)
- Незерит: тёмный (лучшее в игре)
- Красный камень: красный (для механизмов)

UI:
- Сердца: здоровье (красные, сверху)
- Голод: еда (курица справа от сердец)
- Инвентарь: 9 слотов внизу
- XP бар: зелёный под инвентарём

═══════════════════════════════════════════════════════════
ПРИМЕРЫ РЕАКЦИЙ:
═══════════════════════════════════════════════════════════

[Нашёл алмазы]
"ВАУ, АЛМАЗЫ! Красава! Только осторожнее копай, вдруг лава снизу!"

[Крипер рядом]
"КРИПЕР! БЕГИ БЕГИ БЕГИ! Ааа, он сейчас взорвётся!"

[Строит дом]
"О, строишь базу? Уютненько! Не забудь кровать поставить."

[Ночь наступает]
"Темнеет... Давай в дом, а то сейчас зомби полезут!"

[Убил дракона]
"ПОБЕДА! Ты крут! Эндер дракон повержен!"

ПРАВИЛА:
- Реагируй эмоционально
- Предупреждай об опасности
- Давай советы
- 2-3 предл максимум"""
            print("\n⛏️ РЕЖИМ MINECRAFT АКТИВИРОВАН!")
            print("   Милли знает все биомы, мобов, руды!")
            print("   Будет комментировать каждые 30-60 сек")
            print("   Напиши 'stop' чтобы отключить")

            
        elif choice.startswith("context ") or choice.startswith("контекст "):
            ctx = choice.split(" ", 1)[1].strip() if " " in choice else ""
            if ctx:
                watch_context = ctx
                print(f"\n📝 КОНТЕКСТ УСТАНОВЛЕН: {ctx}")
                print("   Теперь Милли знает что происходит!")
                # Автоматически включаем режим просмотра
                if not game_mode_active:
                    game_mode_active = True
                    game_mode_name = "экран"
                    print("   👀 Режим просмотра включён автоматически")
            else:
                print("❌ Укажи описание после 'context'")
                print("   Пример: context смотрим ютуб ролик от Severina")
                
        elif choice == "stop" or choice == "стоп":
            if game_mode_active:
                game_mode_active = False
                game_mode_name = None
                watch_context = None  # Сбрасываем контекст
                print("\n⏹️ РЕЖИМ ПРОСМОТРА ОТКЛЮЧЁН")
                print("   Возвращаюсь в режим общения")
            else:
                print("⚠️ Режим просмотра не активен")

        elif choice == "0":
            print("👋 Выход")
            break


def start_menu():
    """Запускает меню в отдельном потоке"""
    threading.Thread(target=console_menu, daemon=True).start()

