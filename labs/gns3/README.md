# دليل إعداد مختبر سيسكو على GNS3 (GNS3 Lab Setup Guide)

## طوبولوجيا الـ 10 أجهزة سيسكو

يتيح لك هذا الدليل بناء المختبر الافتراضي المكون من 10 أجهزة سيسكو داخل برنامج GNS3 وربطه بسيرفر الأتمتة (Automation Platform).

### الأجهزة المستخدمة:
* **2x Cisco Routers:** R1, R2 (استخدم صورة Cisco c7200 أو Cisco IOSv).
* **8x Cisco Switches:** SW1 إلى SW8 (استخدم Cisco IOU L2 أو Cisco IOSvL2).
* **1x Cloud / NAT Node:** لربط شبكة الإدارة مع كرت الشبكة الافتراضي للكمبيوتر (VMnet1 / Host-Only Adapter).

---

### خطوات الربط والإعداد:

1. **إضافة عقدة السحابة (Cloud/NAT):**
   * أضف عقدة **Cloud** وقم بربطها بكرت الشبكة المخصص للإدارة (مثلاً `VMware Network Adapter VMnet1` أو كرت شبكة وهمي مضبوط على IP: `192.168.100.1` أو `192.168.100.10`).
   * قم بربط الـ Cloud مع سويتش إدارة افتراضي (Ethernet Switch في GNS3).

2. **ربط منافذ الإدارة (Management Links):**
   * قم بربط المنفذ `Gi0/0` (أو `Fa0/0`) من كل جهاز (R1..SW8) بسويتش الإدارة المربوط بالـ Cloud.

3. **ربط منافذ التوصيل الشبكي (Data Plane Links):**
   * `R1 Gi0/1` <---> `R2 Gi0/1` (Core Trunk)
   * `R1 Gi0/2` <---> `SW1 Gi0/1`
   * `R1 Gi0/3` <---> `SW2 Gi0/1`
   * `R2 Gi0/2` <---> `SW1 Gi0/2`
   * `R2 Gi0/3` <---> `SW2 Gi0/2`
   * `SW1 Gi0/1` <---> `SW3 Gi0/1`
   * `SW1 Gi0/2` <---> `SW4 Gi0/1`
   * `SW1 Gi0/3` <---> `SW5 Gi0/1`
   * `SW2 Gi0/1` <---> `SW6 Gi0/1`
   * `SW2 Gi0/2` <---> `SW7 Gi0/1`
   * `SW2 Gi0/3` <---> `SW8 Gi0/1`

4. **تطبيق الإعدادات الأولية (Bootstrap Configs):**
   * افتح الـ Console لكل جهاز.
   * انسخ والصق محتوى الملف المقابل من المجلد `labs/bootstrap_configs/` (مثلاً: `R1.cfg` على الراوتر R1 وهكذا).
   * اكتب `write memory` لحفظ التكوين في الـ NVRAM.
