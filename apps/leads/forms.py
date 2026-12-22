from django import forms
from django.core import signing
from django.core.validators import MaxLengthValidator
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from apps.services.models import Service
from apps.training.models import Course, TrainingGroup

from .models import Lead, PriceModifier, PriceRule
from .phone import normalize_phone

CALC_SALT = "leads.calculator"
CALC_MAX_AGE = 60 * 60 * 24  # kalkulyator natijasi bilan ariza 1 kun ichida yuboriladi

# Hisob birligi → arizadagi son maydoni
UNIT_COUNT_FIELD = {
    PriceRule.Unit.EQUIPMENT: "equipment_count",
    PriceRule.Unit.PERSON: "people_count",
    PriceRule.Unit.WORKPLACE: "workplaces_count",
}


class ServiceChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return obj.menu_title


class LeadForm(forms.ModelForm):
    """Sayt formasi. `website` — bot tuzog'i (odam ko'rmaydi), `calc` — imzolangan kalkulyator natijasi."""

    service = ServiceChoiceField(
        label=_("Sizni nima qiziqtiradi?"),
        queryset=Service.objects.none(),
        required=False,
        empty_label=_("Maslahat kerak"),
    )
    consent = forms.BooleanField(
        required=True,
        error_messages={"required": _("Davom etish uchun roziligingiz kerak.")},
    )
    website = forms.CharField(
        required=False,
        label=_("Bu maydonni bo'sh qoldiring"),
        widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}),
    )
    phone = forms.CharField(
        label=_("Telefon"),
        max_length=30,  # foydalanuvchi bo'shliq va qavslar bilan yozadi, clean_phone qisqartiradi
        widget=forms.TextInput(
            attrs={
                "type": "tel",
                "inputmode": "tel",
                "autocomplete": "tel",
                "placeholder": "+998 90 123-45-67",
            }
        ),
    )
    source_url = forms.CharField(required=False, max_length=500, widget=forms.HiddenInput)
    calc = forms.CharField(required=False, widget=forms.HiddenInput)
    # "Kursga yozilish": kurs va guruh sahifadan keladi, foydalanuvchiga matn sifatida ko'rsatiladi.
    course = forms.ModelChoiceField(
        queryset=Course.objects.none(), required=False, widget=forms.HiddenInput
    )
    training_group = forms.ModelChoiceField(
        queryset=TrainingGroup.objects.none(), required=False, widget=forms.HiddenInput
    )

    class Meta:
        model = Lead
        fields = [
            "name",
            "phone",
            "service",
            "organization_name",
            "message",
            "consent",
            "course",
            "training_group",
        ]
        labels = {
            "name": _("Ismingiz"),
            "organization_name": _("Tashkilot"),
            "message": _("Xabar"),
        }
        widgets = {
            "name": forms.TextInput(attrs={"autocomplete": "name"}),
            "organization_name": forms.TextInput(attrs={"autocomplete": "organization"}),
            "message": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["service"].queryset = Service.objects.active().order_by(
            "-is_primary", "order", "pk"
        )
        self.fields["course"].queryset = Course.objects.filter(is_active=True)
        self.fields["training_group"].queryset = TrainingGroup.objects.upcoming()
        self.fields["name"].max_length = 120
        self.fields["organization_name"].required = False
        self.fields["message"].validators.append(MaxLengthValidator(2000))
        self.fields["message"].widget.attrs["maxlength"] = 2000
        self.fields["consent"].label = format_html(
            '{} (<a href="{}" class="underline underline-offset-2 hover:text-accent" target="_blank">{}</a>)',
            _("Shaxsiy ma'lumotlarimni qayta ishlashga roziman"),
            reverse("core:privacy"),
            _("maxfiylik siyosati"),
        )
        if not self.is_bound and not self.initial.get("phone"):
            self.initial["phone"] = "+998 "
        self.quote = None

    @property
    def is_bot(self) -> bool:
        return bool(self.cleaned_data.get("website"))

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        if len(name) < 2:
            raise forms.ValidationError(_("Ismingizni yozing."))
        return name

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data["phone"])
        if not phone:
            raise forms.ValidationError(
                _("Telefon raqamini to'liq yozing, masalan: +998 90 123-45-67")
            )
        return phone

    def clean_source_url(self):
        url = self.cleaned_data.get("source_url", "")
        # Faqat shu saytdagi nisbiy manzil (tashqi havola yoki "//domen" emas)
        return url if url.startswith("/") and not url.startswith("//") else ""

    def clean(self):
        data = super().clean()
        group = data.get("training_group")
        if group is not None:
            data["course"] = group.course
        return data

    def enrollment(self):
        """Tanlangan kurs va guruh (forma ustida ko'rsatish uchun)."""
        field_course, field_group = self["course"], self["training_group"]
        course = _pick(self.fields["course"].queryset, field_course.value())
        group = _pick(self.fields["training_group"].queryset, field_group.value())
        if group is not None:
            course = group.course
        return course, group

    def clean_calc(self):
        raw = self.cleaned_data.get("calc")
        if not raw:
            return None
        try:
            self.quote = signing.loads(raw, salt=CALC_SALT, max_age=CALC_MAX_AGE)
        except signing.BadSignature:
            # Eskirgan yoki o'zgartirilgan: arizani baribir qabul qilamiz, hisobsiz.
            self.quote = None
        return self.quote

    def save(self, commit=True):
        lead = super().save(commit=False)
        lead.source_url = self.cleaned_data.get("source_url", "")
        quote = self.quote
        if quote:
            lead.calculator_data = quote
            rule = PriceRule.objects.filter(service_id=quote.get("service_id")).first()
            if rule:
                lead.service = lead.service or rule.service
                setattr(lead, UNIT_COUNT_FIELD[rule.unit], quote.get("quantity"))
        if commit:
            lead.save()
        return lead


def _pick(queryset, value):
    if value in (None, ""):
        return None
    if hasattr(value, "pk"):
        return value
    try:
        return queryset.filter(pk=int(value)).first()
    except (TypeError, ValueError):
        return None


def sign_quote(quote: dict) -> str:
    return signing.dumps(quote, salt=CALC_SALT, compress=True)


class CalculatorForm(forms.Form):
    """Xizmat tanlanganda shu xizmatning ko'paytuvchilari maydon bo'lib qo'shiladi."""

    rule = forms.ModelChoiceField(
        label=_("Xizmat"), queryset=PriceRule.objects.none(), empty_label=None
    )
    quantity = forms.IntegerField(label=_("Soni"), min_value=1, initial=1)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        rules = (
            PriceRule.objects.filter(is_active=True, service__is_active=True)
            .select_related("service")
            .order_by("-service__is_primary", "service__order", "pk")
        )
        self.fields["rule"].queryset = rules
        self.fields["rule"].label_from_instance = lambda r: r.service.menu_title
        self.rule = self._selected_rule(rules)
        self.modifier_fields = []
        if self.rule is None:
            return
        self.fields["quantity"].label = {
            PriceRule.Unit.EQUIPMENT: _("Uskunalar soni"),
            PriceRule.Unit.PERSON: _("Xodimlar soni"),
            PriceRule.Unit.WORKPLACE: _("Ish joylari soni"),
        }[self.rule.unit]
        self.fields["quantity"].widget.attrs.update({"inputmode": "numeric", "min": 1})
        by_kind: dict[str, list[PriceModifier]] = {}
        for modifier in self.rule.modifiers.filter(is_active=True):
            by_kind.setdefault(modifier.kind, []).append(modifier)
        for kind, items in by_kind.items():
            name = f"mod_{kind}"
            choices = [(str(m.pk), m.name) for m in items]
            if kind == PriceModifier.Kind.FACTOR:
                self.fields[name] = forms.MultipleChoiceField(
                    label=_("Qo'shimcha shartlar"),
                    choices=choices,
                    required=False,
                    widget=forms.CheckboxSelectMultiple,
                )
            else:
                label = (
                    _("Uskuna turi") if kind == PriceModifier.Kind.EQUIPMENT_TYPE else _("Format")
                )
                self.fields[name] = forms.ChoiceField(label=label, choices=choices)
            self.modifier_fields.append(name)

    def _selected_rule(self, rules):
        key = self.add_prefix("rule")
        value = self.data.get(key) if self.is_bound else self.initial.get("rule")
        if hasattr(value, "pk"):
            return value
        rule = rules.filter(pk=value).first() if str(value or "").isdigit() else None
        return rule or rules.first()

    def clean(self):
        data = super().clean()
        rule = data.get("rule")
        if rule and data.get("quantity") and data["quantity"] > rule.max_quantity:
            self.add_error(
                "quantity",
                _("%(max)s dan ko'p bo'lsa narx alohida kelishiladi: ariza qoldiring.")
                % {"max": rule.max_quantity},
            )
        return data

    def selected_modifiers(self) -> list[PriceModifier]:
        ids = []
        for name in self.modifier_fields:
            value = self.cleaned_data.get(name)
            ids += value if isinstance(value, list) else [value]
        ids = [int(i) for i in ids if str(i).isdigit()]
        return list(self.rule.modifiers.filter(is_active=True, pk__in=ids))


def default_calculator_form(rule_pk=None, quantity=1) -> CalculatorForm:
    """Boshlang'ich holat: tanlangan (yoki birinchi) xizmat, har guruhda birinchi variant. Darhol hisoblanadi."""
    probe = CalculatorForm(initial={"rule": rule_pk} if rule_pk else {})
    if probe.rule is None:
        return probe
    try:
        quantity = max(1, min(int(quantity), probe.rule.max_quantity))
    except (TypeError, ValueError):
        quantity = 1
    data = {"rule": str(probe.rule.pk), "quantity": str(quantity)}
    for name in probe.modifier_fields:
        field = probe.fields[name]
        if not isinstance(field, forms.MultipleChoiceField) and field.choices:
            data[name] = field.choices[0][0]
    return CalculatorForm(data)
