"""Demo prices move from dollars to Egyptian pounds, and two descriptions follow the new photos.

Only rows that still hold the original demo value change, so edits made in the admin stay.
"""

from django.db import migrations

# slug: (old price, new price)
PRICES = {'california-roll': ('25.00', '295.00'),
 'chicken-ramen': ('17.00', '330.00'),
 'chilli-edamame': ('7.00', '110.00'),
 'dragon-roll': ('22.00', '420.00'),
 'garden-roll': ('14.00', '220.00'),
 'garnell-special': ('19.50', '390.00'),
 'iced-matcha': ('6.50', '125.00'),
 'miso-soup': ('6.00', '95.00'),
 'mochi-trio': ('9.00', '165.00'),
 'prawn-gyoza': ('10.00', '185.00'),
 'salmon-nigiri': ('11.00', '190.00'),
 'salmon-poke-bowl': ('18.00', '380.00'),
 'salmon-sashimi': ('17.00', '340.00'),
 'spicy-lemon-roll': ('20.00', '360.00'),
 'spicy-tuna-poke': ('19.00', '395.00'),
 'tamago-nigiri': ('8.00', '120.00'),
 'tofu-rainbow-bowl': ('15.00', '290.00'),
 'tuna-nigiri': ('13.00', '210.00')}

# language: [(old description, new description)]
TEXTS = {'ar': [('رول كابوريا مقرمش بالبانكو مع مايونيز الليمون والفلفل الحار وتوبيكو برتقالي. ست '
         'قطع.',
         'رول كابوريا بالسمسم المحمص، يعلوه مايونيز الليمون والفلفل الحار. ست قطع.'),
        ('قطعتان من الأومليت الياباني الحلو مثبتتان بشريط من النوري.',
         'قطعتان من الأومليت الياباني الحلو فوق أرز دافئ متبل.')],
 'en': [('Crisp panko-fried crab roll with lemon mayo, chilli and orange tobiko. Six pieces.',
         'Crab roll in toasted sesame, topped with lemon mayo and chilli. Six pieces.'),
        ('Two pieces of sweet layered omelette held with a nori band.',
         'Two pieces of sweet layered omelette over warm seasoned rice.')],
 'es': [('Roll de cangrejo rebozado en panko con mayonesa de limón, chile y tobiko naranja. '
         'Seis piezas.',
         'Roll de cangrejo con sésamo tostado, mayonesa de limón y chile. Seis piezas.'),
        ('Dos piezas de tortilla dulce en capas, sujetas con una tira de nori.',
         'Dos piezas de tortilla dulce en capas sobre arroz templado aliñado.')],
 'fr': [('Roll au crabe pané au panko, mayonnaise au citron, piment et tobiko orange. Six '
         'pièces.',
         'Roll au crabe et sésame grillé, garni de mayonnaise au citron et de piment. Six '
         'pièces.'),
        ("Deux pièces d'omelette sucrée en couches, tenues par une bande de nori.",
         "Deux pièces d'omelette sucrée en couches sur du riz tiède assaisonné.")]}


def apply(apps, schema_editor):
    Dish = apps.get_model("menu", "Dish")
    DishTranslation = apps.get_model("menu", "DishTranslation")
    for slug, (old, new) in PRICES.items():
        Dish.objects.filter(slug=slug, price=old).update(price=new)
    for language, rows in TEXTS.items():
        for old, new in rows:
            if language == "en":
                Dish.objects.filter(description=old).update(description=new)
            else:
                DishTranslation.objects.filter(language=language, description=old).update(
                    description=new
                )


class Migration(migrations.Migration):
    dependencies = [("menu", "0003_categorytranslation_dishtranslation_and_more")]

    operations = [migrations.RunPython(apply, migrations.RunPython.noop)]
