# Kelajak rejasi (ROADMAP)

Hozirgi tizimdagi modellar kelajakdagi bo'limlar uchun asos bo'ladi. Bu fayl g) bosqichida to'ldiriladi; quyida sertifikatlar bilan bog'liq qism.

## Mavjud asos (S bosqichi)

| Model | Kelajakda nima bilan bog'lanadi |
|---|---|
| `registry.Organization` | Mijoz kabineti (korxona o'z xodimlari va uskunalarini ko'radi), `leads.Lead.organization`, shartnomalar |
| `registry.Person` | Mijoz kabinetida xodimlar ro'yxati; o'qishga qayta yozish eslatmalari |
| `registry.Equipment`, `Inspection` | Tekshiruv rejasi va inspektorlar yuklamasi (KPI), keyingi tekshiruv eslatmalari |
| `training.TrainingGroup` | Davomat (`attendance`), o'qituvchi yuklamasi, ish haqi hisobi (`payroll`) |
| `certificates.Certificate` | Mijoz kabinetida PDF yuklab olish; muddati tugashidan 30 kun oldin xabar |
| `accounts.User` (`is_inspector`) | Xodimlar bo'limi (`staff`), KPI |

## Rejalashtirilgan bo'limlar

1. **Mijoz kabineti** (`/kabinet/`): korxona foydalanuvchisi faqat o'z `Organization`iga tegishli sertifikatlar, uskunalar va hisobotni ko'radi.
   Hisobot `registry.reports`da tayyor.
2. **Eslatmalar:** `Certificate.objects.expiring(30)` va `Inspection.next_inspection_date` bo'yicha korxonaga email/Telegram xabari.
3. **Ichki panel** (`/panel/` rezerv qilingan):
   - xodimlar, ish haqi, davomat, loyihalar (`projects.Project` → `leads.Lead`), KPI.
4. **Davlat reestri bilan integratsiya:** API bo'lsa, berilgan sertifikatlarni avtomatik yuborish.
