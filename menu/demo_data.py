"""The demo menu used by ``manage.py seed_demo``."""

CATEGORIES = [
    ("Signature rolls", "signature-rolls"),
    ("Nigiri & sashimi", "nigiri-sashimi"),
    ("Poke bowls", "poke-bowls"),
    ("Hot kitchen", "hot-kitchen"),
    ("Desserts & drinks", "desserts-drinks"),
]

# category, name, price, art, flags (v = vegetarian, s = spicy, r = raw fish, f = featured), description
DISHES = [
    (
        0,
        "Garnell Special",
        "390.00",
        "garnell-special",
        "rf",
        "Salmon and avocado inside, torched salmon and spring onion on top. Six pieces.",
    ),
    (
        0,
        "Spicy Lemon Roll",
        "360.00",
        "spicy-roll",
        "s",
        "Crab roll in toasted sesame, topped with lemon mayo and chilli. Six pieces.",
    ),
    (
        0,
        "California Roll",
        "295.00",
        "california",
        "",
        "Crab, cucumber and avocado rolled in bright tobiko. Six pieces.",
    ),
    (
        0,
        "Dragon Roll",
        "420.00",
        "dragon",
        "",
        "Prawn tempura under a layer of sliced avocado, with sweet eel sauce. Six pieces.",
    ),
    (
        0,
        "Garden Roll",
        "220.00",
        "garden",
        "v",
        "Cucumber, avocado, carrot and pickled radish with toasted sesame. Six pieces.",
    ),
    (
        1,
        "Salmon Nigiri",
        "190.00",
        "nigiri-salmon",
        "rf",
        "Two pieces of Atlantic salmon over warm seasoned rice.",
    ),
    (
        1,
        "Tuna Nigiri",
        "210.00",
        "nigiri-tuna",
        "r",
        "Two pieces of lean yellowfin tuna with a touch of wasabi.",
    ),
    (
        1,
        "Tamago Nigiri",
        "120.00",
        "nigiri-tamago",
        "v",
        "Two pieces of sweet layered omelette over warm seasoned rice.",
    ),
    (
        1,
        "Salmon Sashimi",
        "340.00",
        "sashimi",
        "r",
        "Six thick slices of salmon with shiso and pickled ginger.",
    ),
    (
        2,
        "Salmon Poke Bowl",
        "380.00",
        "poke-salmon",
        "rf",
        "Soy-marinated salmon, edamame, avocado, radish and crispy onion over sushi rice.",
    ),
    (
        2,
        "Spicy Tuna Poke",
        "395.00",
        "poke-tuna",
        "sr",
        "Tuna in chilli mayo with cucumber, seaweed, carrot and sesame.",
    ),
    (
        2,
        "Tofu Rainbow Bowl",
        "290.00",
        "poke-tofu",
        "v",
        "Glazed tofu, red cabbage, sweetcorn, edamame and carrot over rice.",
    ),
    (
        3,
        "Chicken Ramen",
        "330.00",
        "ramen",
        "f",
        "Slow-cooked chicken broth, springy noodles, soft egg, corn and nori.",
    ),
    (
        3,
        "Miso Soup",
        "95.00",
        "miso",
        "",
        "White miso in bonito stock with silken tofu, wakame and spring onion.",
    ),
    (
        3,
        "Prawn Gyoza",
        "185.00",
        "gyoza",
        "",
        "Six pan-fried dumplings with a soy and rice vinegar dip.",
    ),
    (
        3,
        "Chilli Edamame",
        "110.00",
        "edamame",
        "vs",
        "Steamed soybeans tossed with garlic, chilli and sea salt.",
    ),
    (
        4,
        "Mochi Trio",
        "165.00",
        "mochi",
        "v",
        "Strawberry, matcha and mango ice cream in soft rice dough.",
    ),
    (
        4,
        "Iced Matcha",
        "125.00",
        "matcha",
        "v",
        "Stone-ground matcha whisked over ice with your choice of milk.",
    ),
]


# Translations are in the same order as CATEGORIES and DISHES.
TRANSLATIONS = {
    "ar": {
        "categories": [
            "رولات مميزة",
            "نيجيري وساشيمي",
            "أطباق بوكي",
            "أطباق ساخنة",
            "حلويات ومشروبات",
        ],
        "dishes": [
            (
                "جارنيل سبيشال",
                "سلمون وأفوكادو من الداخل، وسلمون مشوي باللهب وبصل أخضر على الوجه. ست قطع.",
            ),
            (
                "رول الليمون الحار",
                "رول كابوريا بالسمسم المحمص، يعلوه مايونيز الليمون والفلفل الحار. ست قطع.",
            ),
            ("كاليفورنيا رول", "كابوريا وخيار وأفوكادو ملفوفة بالتوبيكو. ست قطع."),
            (
                "دراجون رول",
                "جمبري تمبورا تحت طبقة من شرائح الأفوكادو مع صوص الأنقليس الحلو. ست قطع.",
            ),
            ("رول الحديقة", "خيار وأفوكادو وجزر وفجل مخلل مع سمسم محمص. ست قطع."),
            ("نيجيري سلمون", "قطعتان من السلمون الأطلسي فوق أرز دافئ متبل."),
            ("نيجيري تونة", "قطعتان من التونة الصفراء مع لمسة من الوسابي."),
            ("نيجيري تاماغو", "قطعتان من الأومليت الياباني الحلو فوق أرز دافئ متبل."),
            ("ساشيمي سلمون", "ست شرائح سميكة من السلمون مع الشيسو والزنجبيل المخلل."),
            (
                "بوكي السلمون",
                "سلمون متبل بالصويا وإدامامي وأفوكادو وفجل وبصل مقرمش فوق أرز السوشي.",
            ),
            ("بوكي التونة الحارة", "تونة بمايونيز الفلفل الحار مع خيار وأعشاب بحرية وجزر وسمسم."),
            (
                "بوكي التوفو الملون",
                "توفو مغطى بالصوص وكرنب أحمر وذرة حلوة وإدامامي وجزر فوق الأرز.",
            ),
            ("رامن الدجاج", "مرق دجاج مطبوخ على نار هادئة مع نودلز وبيضة طرية وذرة ونوري."),
            ("شوربة ميسو", "ميسو أبيض في مرق البونيتو مع توفو ناعم وواكامي وبصل أخضر."),
            ("جيوزا الجمبري", "ست قطع محمرة في المقلاة مع صوص الصويا وخل الأرز."),
            ("إدامامي حار", "فول صويا أخضر على البخار مع ثوم وفلفل حار وملح بحري."),
            ("ثلاثية الموتشي", "آيس كريم فراولة وماتشا ومانجو في عجينة أرز طرية."),
            ("ماتشا مثلجة", "ماتشا مطحونة بالحجر مخفوقة على الثلج مع الحليب الذي تختاره."),
        ],
    },
    "fr": {
        "categories": [
            "Rolls signature",
            "Nigiris et sashimis",
            "Poke bowls",
            "Plats chauds",
            "Desserts et boissons",
        ],
        "dishes": [
            (
                "Garnell Spécial",
                "Saumon et avocat à l'intérieur, saumon flambé et ciboule sur le dessus. Six pièces.",
            ),
            (
                "Roll citron épicé",
                "Roll au crabe et sésame grillé, garni de mayonnaise au citron et de piment. Six pièces.",
            ),
            ("California Roll", "Crabe, concombre et avocat roulés dans du tobiko. Six pièces."),
            (
                "Dragon Roll",
                "Tempura de crevette sous de fines tranches d'avocat, sauce anguille sucrée. Six pièces.",
            ),
            (
                "Roll du jardin",
                "Concombre, avocat, carotte et radis mariné, sésame grillé. Six pièces.",
            ),
            ("Nigiri saumon", "Deux pièces de saumon de l'Atlantique sur du riz tiède assaisonné."),
            ("Nigiri thon", "Deux pièces de thon albacore maigre, une touche de wasabi."),
            (
                "Nigiri tamago",
                "Deux pièces d'omelette sucrée en couches sur du riz tiède assaisonné.",
            ),
            ("Sashimi de saumon", "Six tranches épaisses de saumon, shiso et gingembre mariné."),
            (
                "Poke bowl au saumon",
                "Saumon mariné au soja, edamame, avocat, radis et oignon croustillant sur riz à sushi.",
            ),
            (
                "Poke au thon épicé",
                "Thon à la mayonnaise pimentée, concombre, algues, carotte et sésame.",
            ),
            (
                "Bowl arc-en-ciel au tofu",
                "Tofu laqué, chou rouge, maïs doux, edamame et carotte sur du riz.",
            ),
            (
                "Ramen au poulet",
                "Bouillon de poulet mijoté, nouilles fermes, œuf mollet, maïs et nori.",
            ),
            ("Soupe miso", "Miso blanc et bouillon de bonite, tofu soyeux, wakamé et ciboule."),
            ("Gyozas aux crevettes", "Six raviolis poêlés, sauce soja et vinaigre de riz."),
            ("Edamame pimenté", "Fèves de soja vapeur, ail, piment et sel de mer."),
            ("Trio de mochis", "Glaces fraise, matcha et mangue dans une pâte de riz moelleuse."),
            (
                "Matcha glacé",
                "Matcha moulu à la pierre, fouetté sur glace, avec le lait de votre choix.",
            ),
        ],
    },
    "es": {
        "categories": [
            "Rolls de la casa",
            "Nigiri y sashimi",
            "Poke bowls",
            "Cocina caliente",
            "Postres y bebidas",
        ],
        "dishes": [
            (
                "Garnell Especial",
                "Salmón y aguacate por dentro, salmón flameado y cebolleta por encima. Seis piezas.",
            ),
            (
                "Roll picante de limón",
                "Roll de cangrejo con sésamo tostado, mayonesa de limón y chile. Seis piezas.",
            ),
            ("California Roll", "Cangrejo, pepino y aguacate cubiertos de tobiko. Seis piezas."),
            (
                "Dragon Roll",
                "Langostino en tempura bajo láminas de aguacate, con salsa dulce de anguila. Seis piezas.",
            ),
            (
                "Roll del huerto",
                "Pepino, aguacate, zanahoria y rábano encurtido con sésamo tostado. Seis piezas.",
            ),
            (
                "Nigiri de salmón",
                "Dos piezas de salmón del Atlántico sobre arroz templado y aliñado.",
            ),
            ("Nigiri de atún", "Dos piezas de atún de aleta amarilla con un toque de wasabi."),
            (
                "Nigiri de tamago",
                "Dos piezas de tortilla dulce en capas sobre arroz templado aliñado.",
            ),
            ("Sashimi de salmón", "Seis cortes gruesos de salmón con shiso y jengibre encurtido."),
            (
                "Poke de salmón",
                "Salmón marinado en soja, edamame, aguacate, rábano y cebolla crujiente sobre arroz de sushi.",
            ),
            (
                "Poke de atún picante",
                "Atún con mayonesa de chile, pepino, algas, zanahoria y sésamo.",
            ),
            (
                "Bowl arcoíris de tofu",
                "Tofu glaseado, col lombarda, maíz dulce, edamame y zanahoria sobre arroz.",
            ),
            ("Ramen de pollo", "Caldo de pollo a fuego lento, fideos, huevo tierno, maíz y nori."),
            ("Sopa de miso", "Miso blanco en caldo de bonito con tofu suave, wakame y cebolleta."),
            (
                "Gyozas de langostino",
                "Seis empanadillas a la plancha con salsa de soja y vinagre de arroz.",
            ),
            ("Edamame picante", "Soja verde al vapor con ajo, chile y sal marina."),
            ("Trío de mochis", "Helado de fresa, matcha y mango en masa suave de arroz."),
            (
                "Matcha con hielo",
                "Matcha molido a la piedra, batido con hielo y la leche que elijas.",
            ),
        ],
    },
}
