from datetime import datetime
from zoneinfo import ZoneInfo

import jdatetime
from hijridate import Gregorian

TEHRAN = ZoneInfo("Asia/Tehran")
WEEKDAYS_FA = ["دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه"]
WEEKDAYS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
HIJRI_DAYS = ["الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def get_date_info():
    now = datetime.now(TEHRAN)
    jalali = jdatetime.date.fromgregorian(date=now.date())
    hijri = Gregorian(now.year, now.month, now.day).to_hijri()
    jalali_day = jalali.timetuple().tm_yday
    year_length = 366 if jalali.isleap() else 365
    remaining = year_length - jalali_day
    return f"""🗓 ساعت و تاریخ :

▪️ ساعت :
 ‏┘─  {now.strftime('%H:%M')}

▪️ تاریخ امروز :
 ┘─  {WEEKDAYS_FA[now.weekday()]} - {jalali.day} {jalali.strftime('%B')} {jalali.year}

▪️ تاریخ قمری :
 ┘─  {HIJRI_DAYS[now.weekday()]} - {hijri.day} {hijri.month_name('ar')} {hijri.year}

▪️ تاریخ میلادی :
 ‏┘─  {WEEKDAYS_EN[now.weekday()]} - {now.year} {now.strftime('%d')} {MONTHS_EN[now.month - 1]}

▪️ روز های سپری شده :
 ┘─  {jalali_day} روز ( {jalali_day / year_length * 100:.2f} درصد )

▪️ روز های باقی مانده :
 ┘─  {remaining} روز ( {remaining / year_length * 100:.2f} درصد )"""
