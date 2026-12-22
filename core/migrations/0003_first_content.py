"""Moves the restaurant's details and the FAQ from code into the database."""

from django.db import migrations

FAQS = [
    {
        "en": ("How much is delivery?", "${delivery_fee}, and free from ${free_delivery_from}. Pickup is always free."),
        "ar": ("كم تكلفة التوصيل؟", "${delivery_fee}، ومجاني للطلبات من ${free_delivery_from}. والاستلام من المطعم مجاني دائمًا."),
        "fr": ("Combien coûte la livraison ?", "${delivery_fee}, et gratuite dès ${free_delivery_from}. Le retrait est toujours gratuit."),
        "es": ("¿Cuánto cuesta el envío?", "${delivery_fee}, y gratis a partir de ${free_delivery_from}. Recoger el pedido siempre es gratis."),
    },
    {
        "en": ("How do I pay?", "In cash or by card when your order arrives or when you pick it up."),
        "ar": ("كيف أدفع؟", "نقدًا أو بالبطاقة عند وصول الطلب أو عند استلامه."),
        "fr": ("Comment payer ?", "En espèces ou par carte, à la livraison ou au retrait."),
        "es": ("¿Cómo pago?", "En efectivo o con tarjeta al recibir el pedido o al recogerlo."),
    },
    {
        "en": ("Can I cancel an order?", "Yes, from the order page, until the kitchen starts preparing it."),
        "ar": ("هل يمكنني إلغاء الطلب؟", "نعم، من صفحة الطلب، إلى أن يبدأ المطبخ في تحضيره."),
        "fr": ("Puis-je annuler une commande ?", "Oui, depuis la page de la commande, tant que la cuisine n'a pas commencé."),
        "es": ("¿Puedo cancelar un pedido?", "Sí, desde la página del pedido, hasta que la cocina empiece a prepararlo."),
    },
    {
        "en": ("Can I change a booking?", "Cancel it online with your booking code, then pick a new time."),
        "ar": ("هل يمكنني تغيير الحجز؟", "ألغِ الحجز من الموقع برمز الحجز، ثم اختر موعدًا جديدًا."),
        "fr": ("Puis-je modifier une réservation ?", "Annulez-la en ligne avec votre code, puis choisissez une autre heure."),
        "es": ("¿Puedo cambiar una reserva?", "Cancélala en línea con tu código y elige otra hora."),
    },
    {
        "en": ("How big a group can you seat?", "Up to {max_party} guests online. For more, send us a message."),
        "ar": ("ما أكبر مجموعة يمكنكم استقبالها؟", "حتى {max_party} ضيفًا عبر الموقع. للأعداد الأكبر، راسلنا."),
        "fr": ("Quelle taille de groupe acceptez-vous ?", "Jusqu'à {max_party} personnes en ligne. Au-delà, écrivez-nous."),
        "es": ("¿Qué tamaño de grupo aceptan?", "Hasta {max_party} personas en línea. Para más, escríbenos."),
    },
]


def add(apps, schema_editor):
    Restaurant = apps.get_model("core", "Restaurant")
    Faq = apps.get_model("core", "Faq")
    FaqTranslation = apps.get_model("core", "FaqTranslation")
    Restaurant.objects.get_or_create(pk=1)
    for position, texts in enumerate(FAQS):
        question, answer = texts["en"]
        faq = Faq.objects.create(question=question, answer=answer, position=position)
        for language in ("ar", "fr", "es"):
            question, answer = texts[language]
            FaqTranslation.objects.create(
                faq=faq, language=language, question=question, answer=answer
            )


class Migration(migrations.Migration):
    dependencies = [("core", "0002_faq_faqtranslation_restaurant_contactmessage_user_and_more")]

    operations = [migrations.RunPython(add, migrations.RunPython.noop)]
