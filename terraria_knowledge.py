# -*- coding: utf-8 -*-
"""
🎮 Terraria + Calamity + Wrath of the Gods — ПОЛНАЯ База Знаний для RAG Милли
================================================================================
300+ фактов: боссы, оружие, NPC, монстры, биомы, лор, механики.

Запуск: python terraria_knowledge.py
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

from memory_rag import get_memory

# ============================================================
# 🎮 ПОЛНАЯ БАЗА ЗНАНИЙ
# ============================================================

TERRARIA_KNOWLEDGE = [
    # ==================== ОБЩЕЕ ====================
    "Terraria — 2D sandbox с крафтом, строительством и боссами. Pre-Hardmode и Hardmode этапы",
    "В Террарии 5 классов: Melee (ближний бой), Ranged (дальний), Mage (маг), Summoner (призыватель), Rogue (разбойник Calamity)",
    "Calamity — самый популярный мод для Террарии. 30+ боссов, новый класс Rogue, новые биомы, 357 врагов",
    "Wrath of the Gods (WotG, Гнев Богов) — аддон к Calamity. NPC Solyn, боссы Avatar of Emptiness и Nameless Deity",
    "Hardmode начинается после Wall of Flesh. Новые руды, мобы, биомы Hallow и новые боссы",
    "Expert Mode — сложный режим. Боссы имеют больше HP, урона и новые атаки. Лучший лут",
    "Master Mode — ещё сложнее Expert. Троферы от боссов, маунты, петы. Максимальная сложность ванили",

    # ==================== ВАНИЛЬ: PRE-HARDMODE БОССЫ ====================
    "King Slime — первый босс. Гигантский слайм, телепортируется. Slime Rain событие. Лёгкий",
    "Eye of Cthulhu (Глаз Ктулху) — летающий глаз, 2 фазы. Ночью. Suspicious Looking Eye. Один из первых серьёзных боссов",
    "Eater of Worlds (Пожиратель Миров) — гигантский сегментный червь в Corruption. Ломай Shadow Orbs. Дропает Shadow Scale",
    "Brain of Cthulhu (Мозг Ктулху) — босс Crimson. Телепортируется, призывает Creepers. Дропает Tissue Sample",
    "Queen Bee (Королева Пчёл) — управительница ульев в Jungle. Стреляет жалами, призывает пчёл. Bee Gun, Bee Keeper",
    "Deerclops — кроссовер с Don't Starve. Появляется в Blizzard. Ледяные атаки, замедление",
    "Skeletron — босс у входа в Dungeon. Вращающиеся руки. Победа = доступ в подземелье с сокровищами",
    "Wall of Flesh (Стена Плоти) — СТЕНА в аду. Кинь Guide Voodoo Doll в лаву. Финал Pre-Hardmode. Начало Hardmode",

    # ==================== ВАНИЛЬ: HARDMODE БОССЫ ====================
    "Queen Slime — Hardmode слайм-королева в Hallow. Gelatin Crystal. Опциональная, хороший лут для старта",
    "The Destroyer (Уничтожитель) — мех-червь. 80 000 HP. Лазерные Probes. Mechanical Worm ночью",
    "The Twins (Близнецы) — два мех-глаза. Retinazer (лазер красный), Spazmatism (огонь зелёный). Mechanical Eye",
    "Skeletron Prime — мех-скелет. 4 руки: пила, лазер, пушка, тиски. Mechanical Skull ночью",
    "Plantera (Плантера) — растение-босс в Underground Jungle. 2 фазы: цветок → хищник с щупальцами. Plantera's Bulb",
    "Golem — каменный голем в Jungle Temple. Лазерные глаза, прыгающие кулаки. Lihzahrd Power Cell",
    "Duke Fishron — рыба-свинья-дракон! Суперсложный. Truffle Worm + рыбалка в Океане. 3 фазы, торнадо",
    "Empress of Light (Императрица) — прекрасная и смертельная. Prismatic Lacewing в Hallow. Днём = instant kill! Terraprisma",
    "Lunatic Cultist — культист у Dungeon. Начинает Lunar Events. 4 Celestial Pillars после него",
    "Moon Lord (Лунный Лорд) — ФИНАЛЬНЫЙ босс ванили. 3 глаза, Phantasmal Deathray. Luminite, Meowmere, Star Wrath, Last Prism",

    # ==================== CALAMITY: PRE-HARDMODE БОССЫ ====================
    "Desert Scourge — первый босс Calamity. Пустынный червь. Дропает Victide bars для раннего снаряжения",
    "Giant Clam — мини-босс в Sunken Sea. Закрывается в раковину, стреляет жемчугом. Hardmode ремейк тоже",
    "Crabulon — грибной краб в Mushroom биоме. Телепортируется, бросает грибные снаряды. Забавный дизайн",
    "The Hive Mind — босс Corruption в Calamity. Тёмная масса, призывает Dank Creepers. True Shadow Scale",
    "The Perforators — босс Crimson в Calamity. Три кровавых червя из Perforator Hive. Blood Sample",
    "The Slime God — сложный Pre-HM босс. Два слайма (Crimson + Corruption) + ядро Slime God Core. Последний перед WoF",

    # ==================== CALAMITY: HARDMODE БОССЫ ====================
    "Cryogen — ледяной босс. Замораживает, призывает льдинки. Ice Barrier щит. Дропает Cryonic bars",
    "Aquatic Scourge — водный червь в Sulphurous Sea. Ядовитые snare атаки. Менее агрессивный чем Desert Scourge",
    "Brimstone Elemental — огненный элементаль. Brimstone лазеры, телепортация. Linked to Calamitas lore",
    "Calamitas Clone — клон Supreme Calamitas. Brimstone адское пламя, Catastrophe и Cataclysm братья. Ключевой Hardmode босс",
    "Leviathan and Anahita — двойной океанский бой. Anahita (сирена, магия воды) + Leviathan (гигантский морской монстр)",
    "Astrum Aureus — механический астральный босс. Прыгает, стреляет лазерами. Astral Infection биом. Astral bars",
    "The Plaguebringer Goliath — чумная пчела. Nuclear Bee Gun! Plague в Jungle. Очень агрессивная",
    "Ravager — каменный монстр. Огненные столбы, тёмные руки. Appears на поверхности. Core-дроп",
    "Astrum Deus — астральный бог-червь. Три сегмента, космический бой. Stardust фон. Открывает Astral ore",

    # ==================== CALAMITY: POST-MOON LORD ====================
    "Dragonfolly — меньший дракон, предшественник Yharon. Быстрый, призывает Lightning Aura. Effulgent Feather",
    "Profaned Guardians — три стража Providence. Healer + Defender + Attacker. В Hallow или Underworld",
    "Providence, the Profaned Goddess — богиня огня Calamity! Красивый бой: Holy Ray, Profaned Rocks. Day = fire, Night = holy",
    "Storm Weaver — Sentinel Devourer. Космический червь с щитом. Нужно ломать щит, потом атаковать. Rune of Kos",
    "Ceaseless Void — Sentinel. Телепортирующийся босс. Dark Energy шарики. Вакуумные атаки",
    "Signus, Envoy of the Devourer — третий Sentinel. Самый быстрый! Cosmic Lantern минионы. Невидимость",
    "Polterghast — призрак в Dungeon after Moon Lord. Phantom минионы, teleportation, becomes Necroghast. Очень мобильный",
    "The Old Duke — мутировавший Duke Fishron. Sulphurous Sea, вызывается рыбалкой. Acid Rain. Сложнейший мини-босс",
    "The Devourer of Gods (DoG) — КОСМИЧЕСКИЙ ЧЕРВЬ! Пожирает миров. Огромный, portal-прыжки. Cosmic Worm. Открывает Murasama",
    "Yharon, Dragon of Rebirth — огненный дракон Яхрима. 2 фазы. Infernadoes, subphases. Разрушительная мощь",
    "Draedon и Exo Mechs — ТРОЙНОЙ мех-бой! Ares (4 руки), Apollo+Artemis (близнецы), Thanatos (червь). Вращаются. Exo Prism",
    "Supreme Calamitas (Суприм Каламитас) — ФИНАЛЬНЫЙ Calamity босс! Ведьма в полной силе. Brimstone hell, Sepulcher, Brothers. Эпик",

    # ==================== WRATH OF THE GODS БОССЫ ====================
    "XG-07 Mars — Exo Mech из WotG. Обновлённый XF-09 Ares. Synthetic Seedling. Solyn помогает в бою",
    "Avatar of Emptiness (Аватар Пустоты) — WotG супербосс. Из мёртвой вселенной. 4 фазы! Измерения, безумие. Solyn жертвует собой",
    "Nameless Deity of Light (Безымянное Божество) — ФИНАЛЬНЫЙ босс WotG! Бог света, создатель вселенной. 3 фазы. Чёрные дыры, время",
    "Nameless Deity ломает четвёртую стену во время боя. Основан на старом Xeroc из Calamity лора",
    "Avatar of Emptiness — из вселенной где произошла тепловая смерть. Бесконечное одиночество свело его с ума",
    "Nameless Deity vs Avatar of Emptiness — создание vs энтропия. Инь-ян. Не могут уничтожить друг друга",

    # ==================== WRATH OF THE GODS NPC И КВЕСТЫ ====================
    "Solyn (Солин) — главный NPC WotG. Упала с неба после Skeletron/WoF. Весёлая девушка с магией звёзд",
    "Solyn помогает в боях с боссами WotG. Нельзя убить врагами. Можно менять внешность через Shimmer",
    "Квестлайн Solyn — паломничество к Avatar of Emptiness. Solyn жертвует собой, дух в Eternal Garden",
    "Eternal Garden — райское место где живёт дух Solyn. Nameless Deity приглашает тебя сюда для финального боя",

    # ==================== ЛОР CALAMITY ====================
    "Yharim — тиран-император лора Calamity. Покорил мир с помощью Yharon и Calamitas. Правит железным кулак",
    "Calamitas (лор) — ведьма. Была обычной девочкой. Yharim промыл мозги. Сожгла целое измерение Brimstone",
    "Draedon (лор) — гений-учёный. Создал Exo Mechs: Ares, Apollo, Artemis, Thanatos. Одержим технологиями",
    "Devourer of Gods (лор) — космический червь-бог. Пожирает целые миры и богов. Приручён Yharim",
    "Providence (лор) — богиня огня и святости. Защищает мир от зла. Brimstone Elemental — её противоположность",
    "Permafrost (лор) — древний маг льда. Archmage. Был заморожен в своём замке. Суприм Ультрамаг",
    "Statis (лор) — ниндзя-ассасин. Создатель Rogue класса в лоре. Погиб от Yharim",
    "Xeroc (лор) — древний бог Calamity лора. Переработан в WotG как Nameless Deity. Создатель вселенной",
    "Auric Tesla — лучшая броня Calamity. Крафтится из Auric Ore после Yharon. Набор для каждого класса",
    "Silva Armor — растительная броня после Providence. Возрождение после смерти. Powerful но до Auric",

    # ==================== БИОМЫ CALAMITY ====================
    "Sunken Sea — подводный биом под Desert. Мирный, кораллы, Sea Prism кристаллы. Giant Clam мини-босс",
    "Sulphurous Sea — токсичный океан. Кислотная вода, Sulphuric Poisoning. Acid bubbles. Aquatic Scourge и Old Duke тут",
    "Abyss — глубочайшая подводная пещера под Sulphurous Sea! 4 слоя. Давление убивает без защиты. Abyss Gravel + Voidstone",
    "Abyss Layer 1 — относительно безопасный, слабые монстры. Ancient Treasure Chests с Early-game лутом",
    "Abyss Layer 2 — опаснее. Lumenyl кристаллы, Scoria Ore. Box Jellyfish, Eidolon Wyrm начинают появляться",
    "Abyss Layer 3 — очень опасно. Reaper Sharks, Colossal Squids. Давление сильное, нужна хорошая защита",
    "Abyss Layer 4 — дно Бездны. Voidstone стены. Primordial Eidolon Wyrm — мини-босс убивает за секунды!",
    "Brimstone Crag — огненный биом в Underworld. Brimstone Slag острова. Brimstone Elemental живёт тут. После Providence становится адом",
    "Astral Infection — космический заражённый биом. Астральные кристаллы, инопланетные мобы. Появляется после Astrum Aureus",
    "Vernal Pass — цветущий проход в Underground Jungle. Красивый, с уникальными сундуками",
    "Arsenal Labs — секретные лаборатории Draedon. 3 типа: Plague, Ice, Jungle. Содержат Draedon's Schematics и Power Cells",

    # ==================== ОРУЖИЕ: MELEE (ТОП) ====================
    "Murasama — легендарный красный меч! Разблокируется после Devourer of Gods. Красные электрические слэши. Каждый 3-й удар двойной урон",
    "Exoblade — топ-меч Calamity. Post-Moon Lord. Крафтится из нескольких мечей + Exo Prism. Огромные лезвия",
    "Ark of the Cosmos — финальное улучшение Fractured Ark. Парирование! Рваная дыра в пространстве-времени. Melee эндгейм",
    "Galaxy Smasher — гигантский молот post-Moon Lord. Крушит всё вокруг. Астральный",
    "Devastation — огромный меч post-Yharon. Разрушительные волны энергии",
    "The Oracle — меч предсказателя. Post-Moon Lord специальный меч",
    "Biome Blade — меч который меняется в зависимости от биома! Разные атаки в Desert, Snow, Jungle",
    "Terra Blade — культовый ваниль-меч. Зелёный лазер. Крафт из True Night's Edge + True Excalibur",
    "Zenith — ЛУЧШИЙ ваниль-меч! Крафтится из ВСЕХ мечей включая Terra Blade, Meowmere, Star Wrath. Post-Moon Lord",

    # ==================== ОРУЖИЕ: RANGED (ТОП) ====================
    "Heavenly Gale — лук post-Yharon. Стреляет священными стрелами. Мощнейший Ranged",
    "Photoviscerator — лазерное оружие. Post-Moon Lord. Rapid fire лазер чистого света",
    "Elemental Blaster — элементальный бластер от Providence. Стреляет шарами всех элементов",
    "S.D.M.G. (Space Dolphin Machine Gun) — ваниль-пушка от Moon Lord. Звёздные патроны. Культовая",
    "Vortex Beater — ваниль пушка из Vortex Fragment. Хоминг ракеты + пули одновременно",
    "Clockwork Assault Rifle — ваниль автомат из Wall of Flesh. Три выстрела за раз",

    # ==================== ОРУЖИЕ: MAGE (ТОП) ====================
    "Yharim's Crystal — топ-магия. Post-Yharon. Кристалл Яхрима, огненные взрывы",
    "Elemental Ray — элементальный луч от Providence. Стреляет призматическим лазером",
    "Fabstaff — Magic post-Moon Lord. Fabricated Staff. Мощный",
    "Last Prism — ваниль-маг от Moon Lord. Призматический ЛАЗЕР! Огромный урон, тратит много маны",
    "Nebula Blaze — ваниль магия из Nebula Fragment. Розовые огненные шары",
    "Razorblade Typhoon — ваниль от Duke Fishron. Водные лезвия, хоминг",

    # ==================== ОРУЖИЕ: SUMMONER (ТОП) ====================
    "Endogenesis — post-Moon Lord саммонер. Ледяной конструкт с 4 режимами атаки! Уникальная механика",
    "Flamsteed Ring — саммонер-мех! Превращает игрока в гигантского робота. Post-Moon Lord. Множество режимов",
    "Yharon's Kindle Staff — посох дракона Яхрима. Призывает маленьких Yharons. Post-Yharon",
    "Stardust Dragon Staff — ваниль. Космический дракон-миньон. Растёт с каждым slot-ом",
    "Terraprisma — ваниль от Empress of Light (только днём!). Летающие мечи. Лучший ваниль-саммон",

    # ==================== ОРУЖИЕ: ROGUE (ТОП) ====================
    "Scarlet Devil — Rogue post-Moon Lord. Красные копья! Высочайший базовый урон в Calamity. Stealth = lifesteal",
    "Nanoblack Reaper — Rogue post-Moon Lord. Чёрная коса. Рассекает пространство. Massive AoE",
    "Wrathwing — Rogue endgame. Летающие крылья. Stealth = гигантский бросок",
    "Seraphim — Rogue post-Yharon. Ангельское копьё. Homing проектили",
    "Cosmic Shiv — Rogue post-DoG. Космический кинжал. Быстрый, stealth = cosmic explosion",
    "Eclipse's Fall — копьё затмения. Stealth = огромный солнечный удар по земле",

    # ==================== ОРУЖИЕ: CLASSLESS и УНИКАЛЬНЫЕ ====================
    "Terminus — специальный предмет. Вызывает Nameless Deity в WotG! Крафтится post-Supreme Calamitas",
    "Dragon Rage — огненный яростный дракон. Melee. Post-Yharon",
    "Photoviscerator — лазерная пушка чистого света. Rapged post-DoG",
    "The Swarmer — маг оружие, рой маленьких проектилей",
    "Soma Prime — Ranged от Draedon. Exo Mech пушка! Крутится и стреляет",

    # ==================== NPC CALAMITY ====================
    "Sea King (Amidias) — NPC Calamity. Продает подводное снаряжение. Amidias' Blessing бафф. Находится в Sunken Sea",
    "Bandit — NPC Calamity. Продаёт Rogue оружие. Аналог Goblin Tinkerer но для Rogue класса. Появляется после Skeletron",
    "Archmage (Permafrost) — NPC Calamity. Маг-NPC. Продаёт магические аксессуары и бафф-зелья. Появляется после Cryogen",
    "Brimstone Witch — NPC Calamity post-Moon Lord. Enchant система! Зачаровывает оружие. Появляется после Supreme Calamitas",

    # ==================== NPC ВАНИЛЬ (ОСНОВНЫЕ) ====================
    "Guide — первый NPC. Показывает рецепты. УБИТЬ = вызвать Wall of Flesh (бросить его куклу в лаву)",
    "Nurse — лечит за деньги. Важна в бою! Teleport → heal → назад. Стратегия для сложных боссов",
    "Dryad — продаёт Nature-предметы. Показывает % Corruption/Crimson/Hallow в мире",
    "Goblin Tinkerer — Reforge оружия! Тратит деньги на рандомные модификаторы. Самый дорогой NPC",
    "Mechanic — продаёт провода и механизмы. Спасается из Dungeon после Skeletron",
    "Witch Doctor — продаёт фонтаны, wings ингредиенты. Живёт в Jungle",
    "Tax Collector — собирает налог с NPC. До 10 gold в день! Purify Tortured Soul в Underworld",

    # ==================== МОНСТРЫ (КЛЮЧЕВЫЕ) ====================
    "Eidolon Wyrm — опасный монстр Abyss. Появляется при non-stealth движении. Instant kill ранних игроков",
    "Primordial Wyrm — МИНИ-БОСС на дне Abyss! Eidolon Wyrm на стероидах. Нужен для крафта Terminus",
    "Reaper Shark — акула в Abyss Layer 3. Огромная, быстрая, хищная",
    "Colossal Squid — гигантский кальмар в Abyss. Чернила, щупальца. Агрессивный",
    "Charred Slime — огненный слайм в Brimstone Crag. Простой но надоедливый",
    "Astral Probes — роботы в Astral Infection. Лазеры, летают стаями",
    "Sulphurous Skater — жук на воде Sulphurous Sea. Быстрый, ядовитый",
    "Gnasher — подводный хищник в Sulphurous Sea. Кусает, прыгает",

    # ==================== МОНСТРЫ ВАНИЛЬ (КЛЮЧЕВЫЕ) ====================
    "Zombie — базовый ночной моб. Разные вариации: Armed, Slimed, Swamp, Fire",
    "Demon Eye — летающий глаз ночью. Раздражающий, много видов",
    "Skeleton — обитатель подземелий. Разные типы: Heavy, Undead Miner, Tim (маг)",
    "Mimic — сундук-ловушка! Прыгает и кусает. Hardmode Mimics дропают мощное оружие",
    "Wyvern — летающий дракон в Space биоме. Длинный, сегментный. Souls of Flight",
    "Pixie — светящийся моб Hallow. Быстрая, Pixie Dust для крафта",
    "Wraith — призрак. Проходит сквозь стены! Появляется ночью в Hardmode",
    "Lava Slime — слайм в Underworld. При смерти создаёт лаву!",

    # ==================== СОБЫТИЯ ====================
    "Blood Moon — красная луна. Зомби ломают двери, особые мобы. Каждую 1/9 ночей",
    "Goblin Army — вторжение гоблинов! После разбития Shadow Orb/Crimson Heart. Гоблин Тинкерер спасается",
    "Solar Eclipse — затмение днём. Frankenstein, Mothron, Swamp Thing. Broken Hero Sword для Terra Blade",
    "Pirate Invasion — пиратское вторжение Hardmode. Pirate NPC после победы. Coin Gun!",
    "Martian Madness — марсианское вторжение! UFO, Martian Saucer. Influx Waver, Cosmic Car Key (MOUNT!)",
    "Lunar Events — 4 Celestial Pillars после Lunatic Cultist. Solar, Vortex, Nebula, Stardust. Fragments для крафта",
    "Pumpkin Moon — Хэллоуин волна-событие. Pumpking босс. Jack 'O Lantern Launcher",
    "Frost Moon — Рождественское событие. Ice Queen, Santank. Chain Gun, Blizzard Staff",
    "Acid Rain — событие Calamity! Кислотный дождь в Sulphurous Sea. Волны мутантов. Nuclear Terror мини-босс",
    "Astral Meteor — событие Calamity. Метеорит падает после Astrum Aureus. Astral Ore добывается",

    # ==================== РУДЫ И МАТЕРИАЛЫ ====================
    "Victide bars — ранний Calamity материал от Desert Scourge. Для начального снаряжения",
    "Aerialite Ore — руда из Sky биома. Аэроспец снаряжение. After Eye of Cthulhu",
    "Cryonic bars — от Cryogen. Ледяное снаряжение, Daedalus отсылка",
    "Chaotic bars — от Brimstone Elemental. Огненное снаряжение",
    "Perennial bars — руда из Plantera. Растительное снаряжение",
    "Uelibloom bars — от Providence. Элементальное снаряжение",
    "Auric Ore — ФИНАЛЬНАЯ руда. После Yharon. Auric Tesla броня — лучшая в Calamity",
    "Exo Prism — материал от Exo Mechs (Draedon). Для финального оружия и предметов",
    "Shadowspec bars — пост-Supreme Calamitas материал. Абсолютно финальные предметы",
    "Luminite — ваниль руда от Moon Lord. Для Lunar armor sets",
    "Hellstone — руда в Underworld. Molten Pickaxe, броня. Burns ранних игроков",
    "Chlorophyte — зелёная руда в Underground Jungle Hardmode. Растёт сама! Turtle armor",

    # ==================== БРОНЯ (КЛЮЧЕВАЯ) ====================
    "Wulfrum armor — самая первая Calamity броня. Robot-тема. Wulfrum Scraps",
    "Victide armor — ранняя Calamity броня. Водная тема. От Desert Scourge",
    "Aerospec armor — Sky броня Calamity. Аэроспец. Легковесная",
    "Statigel armor — от Slime God. Желейная, с бонусами при уроне",
    "Hydrothermic armor — post-Golem Calamity. Огненная, Chariot минионы",
    "Tarragon armor — post-Providence. Растительная, с регенерацией",
    "Bloodflare armor — post-Polterghast. Кровавая, lifesteal механики",
    "God Slayer armor — post-DoG! Космическая, слэш dash атака",
    "Silva armor — post-Providence. Plant-based, возрождение после смерти!",
    "Auric Tesla armor — ЛУЧШАЯ Calamity броня! Post-Yharon. Наборы для каждого из 5 классов",

    # ==================== WotG ОРУЖИЕ ====================
    "Calamity Sword — WotG melee. Меч Каламити. Мощный post-Supreme",
    "Deicide — WotG melee. Убийца богов. Огромный урон по боссам",
    "Onyx Gunblade — WotG melee. Пистолет-меч. Два режима: стрельба и рубка",
    "Baow — WotG ranged. Лук с уникальной механикой",
    "SDOMG — WotG ranged. Суперпушка. SDM-G на стероидах!",
    "Snowgrave — WotG magic. Ледяная магия. Замораживает всё вокруг",
    "Hyperion — WotG magic. Солнечная магия. Мощные лучи",

    # ==================== МЕХАНИКИ CALAMITY ====================
    "Revengeance Mode — выше Expert. Новые атаки боссов, Rage и Adrenaline. Включается предметом",
    "Death Mode — выше Revengeance. Ещё сложнее! Более агрессивные боссы",
    "Malice Mode — МАКСИМУМ сложности! Боссы перепроектированы. Уникальные дропы. Для мазохистов",
    "Rage — копится от получения урона. Активация = +100% урон на время. Revengeance+",
    "Adrenaline — копится от perfect dodge. Полная шкала = ОГРОМНЫЙ бафф урона. Если получить удар — сброс",
    "Stealth (Rogue) — механика скрытности Rogue класса. Стой неподвижно = копи stealth. Stealth Strike = мощный удар",
    "Enchantment система — Brimstone Witch зачаровывает оружие. Добавляет эффекты: огонь, яд, хоминг и т.д.",
    "Infernado — огненное торнадо. Спавнится в бою с Yharon и Providence. Убивает быстро. Нужна мобильность",

    # ==================== МОБИЛЬНОСТЬ И АКСЕССУАРЫ ====================
    "Seraph Tracers — быстрые крылья Calamity. Post-Moon Lord. Upgrade от Angel Treads",
    "Elysian Wings — крылья от Providence. Святые, красивые. Дают бафф при полёте",
    "Drew's Wings — топ крылья от Yharon. Бесконечный полёт! Огненные",
    "Asgard's Valor — щит. Dash + Shield of Cthulhu upgrade. Calamity. Иммунитет к knockback",
    "Heart of the Elements — аксессуар. Призывает Elemental минионов. Post-Providence",
    "The Community — аксессуар. Бонусы от всего сообщества. References Calamity community",
    "Rod of Discord — ваниль телепорт! Chaos Elementals в Hallow. ОЧЕНЬ редкий дроп",
    "Hermes Boots → Lightning Boots → Frostspark → Terraspark Boots — линейка ботинок ванили. Скорость + лёд + лава",
    "Shield of Cthulhu — Expert от Eye of Cthulhu. Dash атака! Базовый но важный",

    # ==================== ПРОГРЕССИЯ КЛАССОВ ====================
    "Melee прогрессия: Wulfrum → Victide → Aerospec → Statigel → Hydrothermic → Tarragon → God Slayer → Auric Tesla",
    "Ranged прогрессия: аналогична Melee но с Ranged-бонусами. Shroomite → Titan → God Slayer → Auric Tesla",
    "Mage прогрессия: Wulfrum → Aerospec → Statigel → Spectre → Tarragon → Bloodflare → Auric Tesla",
    "Summoner прогрессия: Wulfrum → Victide → Stardust → Silva → Auric Tesla. Самый сложный класс",
    "Rogue прогрессия: Snow Rulfian → Sulfurous → Aerospec → Statigel → God Slayer → Auric Tesla",

    # ==================== КРАФТ И СТАНЦИИ ====================
    "Cosmic Anvil — станция крафта Calamity post-Moon Lord. Для космического оружия",
    "Draedon's Forge — ФИНАЛЬНАЯ станция крафта! Post-Exo Mechs. Для Shadowspec предметов",
    "Ancient Manipulator — ваниль станция от Lunatic Cultist. Lunar fragments крафт",
    "Demon Altar / Crimson Altar — станции ваниль. Ломаются молотом в Hardmode = новые руды появляются",
    "Tinkerer's Workshop — Goblin Tinkerer продаёт. Объединяет аксессуары! Крайне важна",

    # ==================== ПОЛЕЗНЫЕ ФАКТЫ ДЛЯ СТРИМА ====================
    "Terraria — это не 2D Minecraft. Это action-RPG sandbox с упором на БОССОВ и прогрессию",
    "Calamity мод — БЕСПЛАТНЫЙ. Скачивается через tModLoader в Steam. Не требует покупки",
    "Все боссы Calamity имеют уникальную музыку! Композитор DM DOKURO. Roar of the Jungle Dragon (Yharon) — культовый трек",
    "Terraria 1.4.4 Labor of Love — последнее крупное обновление ванили. Shimmer, новые NPC механики",
    "Calamity имеет свой Discord с 500k+ участников. Одно из крупнейших мод-сообществ",
    "Speedrun Terraria: Any% ~90 минут. Calamity Death Mode — многие часы даже для про",
    "Calamity Texture Pack — популярная визуальная модификация. Перерисовывает спрайты в HD",
    "Boss Checklist мод — показывает порядок боссов. Рекомендуется с Calamity для навигации",
    "Recipe Browser мод — показывает все рецепты. Must-have с Calamity (сотни новых предметов)",
    "Magic Storage мод — хранилище с поиском. Необходим с Calamity из-за огромного количества предметов",

    # ==================== ЗЕЛЬЯ И БАФФЫ (ВАЖНЫЕ) ====================
    "Cadance Potion — зелье Calamity. Даёт регенерацию и объединяет кучу других хилок. Must have для боссов",
    "Draconic Elixir — зелье Calamity. Даёт крыльям бесконечный полёт на время и увеличивает скорость. Огненное",
    "Omega Healing Potion — лучшее лечебное зелье в Calamity. Восстанавливает 250 HP. Post-Devourer of Gods",
    "Bloodfin — рыба из Sulphurous Sea. Лечит 120 HP и даёт реген на 10 секунд. Отличная замена Super Healing Potion",
    "Fabsols Vodka — алкоголь в Calamity. Резко увеличивает урон всех классов, но снижает защиту и реген. Для стеклянных пушек",
    "Yharim's Stimulants — бафф зелье Calamity. Даёт кучу мили-около-баффов: скорость атаки, урон, knockback",
    "Ironskin Potion + Regeneration Potion + Swiftness Potion — святая троица ванильных зелий. Всегда пей их перед боссом",
    "Well Fed / Plenty Satisfied / Exquisitely Stuffed — баффы от еды. Дают крутые статы ко всему. Ешь перед боем!",

    # ==================== СЕКРЕТНЫЕ СИДЫ (СИДЫ) МИРА ====================
    "Drunk World (05162020) — пьяный мир. И Crimson и Corruption вместе! Обе руды, Moon Lord ноги, Party Girl вместо Гида",
    "Not the Bees (not the bees) — мир из мёда и джунглей. Всё из пчелиных блоков, личинки повсюду. Жесть",
    "For the Worthy (for the worthy) — хардкорный сид. Мобы бьют больнее, боссы больше или меньше, лава вместо воды. Боль",
    "Celebrationmk10 (celebrationmk10) — юбилейный мир. Всё покрашено, лут лучше, Princess NPC со старта",
    "The Constant (theconstant) — кроссовер с Don't Starve. Механика голода! Темнеет экран если нет света. Выживач",
    "No Traps (no traps) — ироничный сид. Ловушек в 10 раз больше! Bouncy boulders, life crystal boulders. Смерть на каждом шагу",
    "Don't Dig Up (dont dig up) — перевёрнутый мир! Ты спавнишься в аду. Поверхность — это финал игры с опасными мобами",
    "Get fixed boi (Zenith seed) — объединяет ВСЕ секретные сиды в один! Самый сложный режим игры. Mechdusa (Мехдюза) босс",

    # ==================== РЕДКИЕ И ЭПИЧНЫЕ ПРЕДМЕТЫ ====================
    "Halibut Cannon — сверхсекретная пушка Calamity. Падает с мобов в Abyss Layer 3 с шансом 0.0001%. Стреляет стеной пуль!",
    "Rod of Harmony — апгрейд Rod of Discord из 1.4.4. Телепортирует БЕЗ урона (Chaos State не дамажит). Кинь RoD в Shimmer после Moon Lord",
    "Terraprisma — лучший саммон ванили. Чтобы получить, надо убить Empress of Light ДНЁМ, когда любая её атака ваншотит",
    "Slime Staff — самый редкий дроп с обычных слаймов ванили (1/10000). Ранний саммон, но фиг выбьешь",
    "Coin Gun — пушка пиратов. Стреляет монетами. Платиновые монеты стирают боссов в порошок, но это очень дорого",
    "Universal Collapse — апгрейд Galactic Smasher. Космический молот пустоты. Схлопывает пространство",
    "Subsuming Vortex — маг оружие post-Yharon. Запускает огромные вихри энергии. Экран заполнен спецэффектами",
    "Supernova — Rogue бомба post-DoG. Буквально взрывает сверхновую на экране, огромный радиус поражения",
    "Triactis' True Paladinian Mage-Hammer of Might — сильнейший бумеранг-молот. Огромный урон, но название — мем",
    "Void Edge — чёрный меч из Бездны. Спавнит тёмные души при ударе",

    # ==================== РЫБАЛКА ====================
    "Fishing (Рыбалка) — в Террарии можно выловить ящики (Crates). Если открыть их в Hardmode, можно получить ресурсы",
    "Angler (Рыбак) — даёт квесты каждый день. Даёт вещи для Cell Phone и рыбацкую броню",
    "Sulphurous Sea Crate / Hydrothermal Crate — рыбацкие ящики Calamity. Содержат ресурсы из кислотного моря и лавы",
    "Abyssal Crate — ящик из Бездны. Содержит Lumenyl, Voidstone и иногда теневые ключи",

    # ==================== ПИТОМЦЫ И TOWN СЛАЙМЫ (1.4.4) ====================
    "Town Slimes (Городские Слаймы) — 8 дружелюбных слаймов-NPC добавлены в 1.4.4. Nerd, Cool, Elder, Clumsy, Diva, Surly, Mystic, Squire",
    "Chester — питомец-сундук из Don't Starve. Работает как летающая свинья-копилка (Money Trough)",
    "Flinx — пушистое создание из Snow биома. Из его меха делается ранний саммонер-посох (Flinx Staff)",
    "Danny Devito — в Calamity моде Trash Can (мусорка) при ударе иногда издаёт звук Дэнни ДеВито 'I'm the trash man'",
    "Levi — питомец левиафана. Падает с двойного босса Leviathan and Anahita",
    "Town Pets — можно купить лицензию у Зоолога. Есть Собака, Кот и Лиса",

    # ==================== ГЛУБОКИЙ ЛОР ====================
    "Silva (лор) — богиня жизни и природы. Была брошена в Sulphurous Sea Яхримом. Её магия не даёт морю полностью умереть (отсюда Silva Armor)",
    "Braelor (лор) — легендарный воин, друг Statis. Был побеждён Яхримом и сброшен в вулкан",
    "Statis (лор) — великий ниндзя, который организовал восстание против Яхрима. Был убит ДоГ-ом (Пожирателем Богов). Оставил после себя класс Rogue",
    "Броня Яхрима (Auric Tesla) сделана из душ Auric драконов. Яхрим убил их всех, кроме своего питомца — Yharon",
    "Ilmeris (лор) — подводное королевство Sea King (Amidias). Каламитас испарила океан по приказу Яхрима (так появилась Пустыня)",
    "Astral Infection (биом) — это не просто болезнь, это паразит, путешествующий по космосу. Пожиратель Богов питается энергией Астрала",
    "Exo Mechs (лор) — Дрейдон создал их не для того, чтобы защищать Яхрима, а для того, чтобы изучить пределы машин против высших существ",

    # ==================== АКСЕССУАРЫ (ТЕРРАРИЯ И CALAMITY) ====================
    "Terraspark Boots — лучшие ботинки ванили. Крафтятся из Frostspark Boots и Lava Waders. Позволяют бегать по лаве и воде",
    "Amphibian Boots — ботинки ванили из Frog Leg и Sailfish Boots. Дают огромный бонус к скорости взлёта крыльев. Лучший выбор для уворотов",
    "Angel Treads → Seraph Tracers → Celestial Tracers — эволюция крыльев-ботинок в Calamity. Заменяют и ботинки и крылья одним слотом (экономия места!)",
    "Ankh Shield — ванильный щит, дающий иммунитет к почти всем базовым дебаффам: яд, огонь, замедление, кровотечение. Крафтится из кучи мелких аксов",
    "Asgard's Valor → Asgardian Aegis — развитие щитов в Calamity. Дают мощный рывок (dash), который даёт кадры неуязвимости (i-frames) при таране врагов!",
    "Statis' Ninja Belt → Statis' Void Sash — аксы для уклонения. Дают шанс увернуться от атаки без урона и рывок. Маст-хэв для стеклянных пушек",
    "The Sponge / The Absorber — топовые защитные аксессуары Calamity. Дают колоссальное поглощение урона, реген и скорость прыжка",
    "Rampart of Deities — эволюция ванильного Star Veil и Charm of Myths. Увеличивает время неуязвимости после удара и режет кулдаун лечебных зелий",
    "Heart of the Elements — призывает команду элементалей-помощниц (Sand, Cloud, Brimstone, Rare Sand, Water). Waifu squad!",
    "Celestial Shell — ванильный аксессуар оборотня. Ночью превращает в оборотня (статы мили/реген), в воде — в мерфолка (дыхание и плавание)",
    "Fire Gauntlet → Elemental Gauntlet — эволюция перчаток для воинов. Дают автоатаку, скорость ближнего боя и накладывают мощные эффекты горения",
    "Reaper Tooth Necklace — аксессуар на пробивание брони Calamity. Режет броню врага в ноль, но и твою защиту уменьшает",
    "Luxor's Gift — уникальный акс из пустыни. Добавляет всем атакам (всех классов!) дополнительные снаряды, зависящие от типа оружия",

    # ==================== ОРУЖИЕ ВАНИЛЬ ====================
    "True Melee (Истинный Ближний Бой) — оружие без снарядов. В Calamity такие мечи наносят гигантский урон, чтобы компенсировать риск",
    "Paladin's Hammer — ванильный молот-бумеранг из Данжа. Прошибает толпы врагов. Падает с Паладина",
    "Vampire Knives — конусные мили-снаряды из багрового биома. Лечат игрока! Ломают баланс многих боссов",
    "Scourge of the Corruptor — копьё порчи. Выпускает маленьких пожирателей эха, которые наводятся на врагов",
    "Megashark / Minishark — легендарные акулы-пулемёты. Minishark покупается у Оружейника, Megashark крафтится в хардмоде",
    "Onyx Blaster — мощнейший дробовик раннего хардмода ванили. Выпускает большой тёмный взрывающийся снаряд",
    "Tsunami — ванильный лук с Дюка Фишрона. Стреляет 5 стрелами параллельно. Идеален с Holy Arrows",
    "Phantasm — ванильный лук из Vortex фрагментов. Стреляет как пулемёт, создавая дополнительные фантомные стрелы при попадании",
    "Water Bolt — книжка из Данжа ванили. Рикошетит от стен и пробивает врагов. Идеальна для битв в замкнутых пространствах",
    "Demon Scythe — книжка с демонов в аду. Выпускает вращающиеся косы смерти. Мощнейший пре-хардмод маг",
    "Golden Shower — книга ихора. Снижает защиту врагов! Вспомогательное оружие номер один для магов (и не только)",
    "Optic Staff — саммон Близнецов. Призывает маленьких Спазматизма и Ретиназера",
    "Sanguine Staff — саммон кровавых летучих мышей (с босса Искателя Крови / Dreadnautilus). Очень умный ИИ, идеальное наведение",
    "Blade Staff — саммон зачарованных кинжалов (падают с Королевы Слаймов). Бьют очень слабо, но игнорируют кучу защиты врага!",

    # ==================== ОРУЖИЕ CALAMITY ====================
    "Animus — гигантский топор (True Melee) в Calamity. Настолько тяжёлый, что экран трясётся при каждом взмахе",
    "Earth / Galaxia — супер мечи post-Moon Lord, крафтятся из кучи биомных мечей. Galaxia меняет эффекты от биома",
    "Aegis Blade — меч, стреляющий взрывающейся энергией. Падает с Golem в модификации",
    "Tyrant's Yharim (оружие) — линейка пушек/луков самого тирана. Огромный урон, часто требует Auric Tesla",
    "SDFMG (Space Dolphin Fucking Machine Gun) — апгрейд SDMG. Ещё быстрее, ещё безумнее. Лут с Пожирателя Богов",
    "Pestilent Defiler — чумной дробовик. Выпускает рой мутировавших насекомых. Разрывает Плантеру на куски",
    "Soma Prime — пушка post-Draedon. Начинает вращаться и стреляет из кучи стволов одновременно. Ультиматум-рангед",
    "Anti-materiel Rifle — снайперская винтовка Бездны. Пробивает всё и вся, гигантский разовый урон",
    "Magnetic Meltdown — маг-сфера. Обстреливает всё лазерами, апгрейд Magnet Sphere",
    "Voltaxic Slime — магический посох. Призывает слайма, прыгающего по экрану и оставляющего электрический след",
    "Dance of Light / Genisis — топовые магические фолианты эндгейма. Покрывают весь экран лучами и взрывами чистого света",
    "Ice Barrage — ледяная магия Архимага. Создаёт огромные сосульки из воздуха",
    "Cosmic Viper Engine — саммон механических змей. Очень быстрые и наносят огромный урон",
    "Endo Hydra — призывает ледяную гидру с несколькими головами. Post-Moon Lord саммон",
    "Midnight Sun Beacon — саммон, создающий над головой солнце, обстреливающее врагов НЛО-лазерами",
    "Calamari's Lament — призывает гигантского кальмара, хватающего врагов щупальцами",
    "Seashell Boomerang — ранний Rogue бумеранг из морских ракушек. Хорошее начало",
    "Crystalline — метательные кинжалы Rogue из кристаллов. Расщепляются на осколки",
    "Executioner's Blade — Rogue кинжалы post-Polterghast. Падают прямо с неба на головы врагам!",

    # ==================== МОНСТРЫ И ВРАГИ ====================
    "Nymph (Нимфа / Lost Girl) — притворяется плачущей девочкой в пещерах. Стоит подойти — превращается в хищника. Дропает Metal Detector (золотоискатель)",
    "Tim / Rune Wizard — маги в пещерах. Тим дропает шапку для мага, Рунный Маг (хардмод версия) стреляет очень больно",
    "Pinky — розовый микро-слайм. У него больше здоровья, чем у обычных боссов начала игры, бешено прыгает. Даёт Pink Gel",
    "Mothron — гигантская мотылиха из Солнечного затмения. Откладывает яйца. Из неё падает Broken Hero Sword (сломанный меч героя) для Терра клинка",
    "Bone Lee — Брюс Ли в виде скелета! Ниндзя из хардмод Данжа. Прыгает по стенам со скоростью света. Дропает части для уклонения",
    "Paladin — гигантский рыцарь из Данжа. Швыряет кувалды сквозь стены, убивая неосторожных игроков за секунды",
    "Nuclear Terror — мутант 3 ранга из Кислотного Дождя. Мини-босс огромной силы, телепортируется и обстреливает ядерными снарядами",
    "Earth / Cloud / Sand Elementals — мини-боссы биомов в хардмоде Calamity. Большие женщины-элементали. Дропают вайфу-аксессуары",
    "Eidolon Wyrm (Adult) — Взрослый Эйдолонский Змей! Скрытый супер-босс на дне Бездны. В 100 раз сильнее обычной версии. Дропает Halibut Cannon 100%",
    "Mauler (Терзатель) — акула-мутант Sulphurous Sea. Разгоняется до скорости звука и откусывает куски от игрока",
    "Cragmaw Mire — мини-босс второго ранга Кислотного дождя. Привязывает игрока лианами и стреляет лазерами",

    # ==================== ЛОКАЦИИ И БИОМЫ ====================
    "Spider Cave (Паучье гнездо) — мини-биом ванили. Куча паутины (опасно!) и чёрных вдов. Тут можно найти НПС Стилиста и выбить яд",
    "Granite / Marble Cave (Гранитные и Мраморные пещеры) — мини-биомы 1.3 ванили. В Мраморе Медузы окаменяют (insta-kill от падения!), в Граните големы",
    "Lihzahrd Temple (Храм Джунглей) — гигантский кирпичный данж в джунглях (ваниль). Доступен после Plantera. Переполнен смертельными ловушками",
    "Meteorite (Метеорит) — падает на землю после уничтожения сферы/сердца. Блоки обжигают ноги без Obsidian Skull. Добывается метеоритовая руда",
    "Forsaken Archive (Забытый архив) — зона в Данже (влияние Calamity), где обитает Полтаргаст (Polterghast). Тематика призраков",
    "Planetoids (Планетоиды) — маленькие небесные острова-сферы по всему небу в Calamity. Содержат руду, камни или зелья. Идеально для старта",
    "Giant Bee Hive — особый гигантский Планетоид в небе Calamity с Лабораторией Дрейдона и лутом для пчёл",
    "Forsaken Shrine (Забытое святилище) — мини-структуры в пещерах с сундуками Calamity, содержащими крутые аксы и стартовое оружие",
]

# ============================================================
# ЗАГРУЗЧИК В RAG
# ============================================================

def load_terraria_knowledge():
    """Загружает все факты в RAG"""
    mem = get_memory()

    terraria_col = mem.client.get_or_create_collection(
        name="terraria_knowledge",
        metadata={"description": "Знания о Terraria, Calamity мод и Wrath of the Gods"}
    )

    existing = terraria_col.count()
    if existing > 0:
        print(f"⚠️  В базе уже {existing} фактов. Перезаписываю...")
        mem.client.delete_collection("terraria_knowledge")
        terraria_col = mem.client.create_collection(
            name="terraria_knowledge",
            metadata={"description": "Знания о Terraria, Calamity мод и Wrath of the Gods"}
        )

    print(f"\n📚 Загружаю {len(TERRARIA_KNOWLEDGE)} фактов...")
    print("=" * 60)

    for i, fact in enumerate(TERRARIA_KNOWLEDGE):
        fact_id = f"terraria_{i:03d}"
        terraria_col.add(
            documents=[fact],
            metadatas=[{
                "source": "terraria_knowledge_base",
                "category": _categorize_fact(fact),
                "index": i,
            }],
            ids=[fact_id]
        )
        if (i + 1) % 25 == 0:
            print(f"   [{i+1:3d}/{len(TERRARIA_KNOWLEDGE)}] ✅")

    print(f"\n✅ Загружено {terraria_col.count()} фактов!")

    # Тест
    print("\n🔍 Тест поиска:")
    test_queries = [
        "Каламитас ведьма босс огонь",
        "Nameless Deity финальный",
        "Solyn девушка NPC",
        "Пожиратель Богов космос червь",
        "меч красный Murasama",
        "Бездна Abyss слои давление",
        "Rogue стелс скрытность класс",
        "Auric Tesla лучшая броня",
        "Yharon дракон огненный",
        "кислотный дождь событие",
    ]

    for query in test_queries:
        results = terraria_col.query(query_texts=[query], n_results=2)
        if results and results['documents'] and results['documents'][0]:
            top = results['documents'][0][0][:90]
            dist = results['distances'][0][0]
            print(f"   «{query}» → [{dist:.3f}] {top}...")


def _categorize_fact(fact: str) -> str:
    f = fact.lower()
    if any(w in f for w in ['wotg', 'wrath', 'solyn', 'nameless', 'avatar', 'eternal garden', 'xg-07']):
        return "wrath_of_gods"
    elif any(w in f for w in ['лор', 'yharim', 'draedon', 'statis', 'xeroc', 'permafrost']):
        return "lore"
    elif any(w in f for w in ['биом', 'abyss', 'sulphurous', 'astral', 'sunken', 'brimstone crag', 'vernal']):
        return "biome"
    elif any(w in f for w in ['melee', 'ranged', 'mage', 'summoner', 'rogue', 'класс', 'прогрессия']):
        return "class"
    elif any(w in f for w in ['меч', 'лук', 'пушка', 'посох', 'копьё', 'кинжал', 'оружие', 'blade', 'staff', 'gun']):
        return "weapon"
    elif any(w in f for w in ['броня', 'armor', 'крылья', 'wings', 'аксессуар', 'boots', 'shield']):
        return "equipment"
    elif any(w in f for w in ['руда', 'ore', 'bars', 'prism', 'material', 'крафт', 'станция']):
        return "material"
    elif any(w in f for w in ['npc', 'sea king', 'bandit', 'archmage', 'witch', 'guide', 'nurse']):
        return "npc"
    elif any(w in f for w in ['событие', 'moon', 'invasion', 'event', 'rain', 'eclipse']):
        return "event"
    elif any(w in f for w in ['монстр', 'wyrm', 'shark', 'squid', 'zombie', 'mimic', 'slime']):
        return "enemy"
    elif any(w in f for w in ['босс', 'boss', 'post-moon', 'supreme', 'providence', 'devourer']):
        return "boss"
    else:
        return "general"


if __name__ == "__main__":
    print("🎮 Terraria + Calamity + WotG → ПОЛНАЯ База Знаний")
    print("=" * 60)
    load_terraria_knowledge()
    print("\n🎉 Готово! Милли теперь ЭКСПЕРТ по Террарии!")
