"""Resolución determinista de expresiones relativas de agenda."""
from datetime import datetime, time, timedelta, timezone
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from atlas.core.errors import ContractError


_WEEKDAYS = {
    "lunes": 0, "martes": 1, "miércoles": 2, "miercoles": 2,
    "jueves": 3, "viernes": 4, "sábado": 5, "sabado": 5, "domingo": 6,
}
_NUMBERS = {
    "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4,
    "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9,
    "diez": 10, "once": 11, "doce": 12,
}
_DATE_PATTERN = re.compile(
    r"\bpasado\s+mañana\b|(?<!de la )\bmañana\b|\bhoy\b|"
    r"\b(?:el|este|próximo|proximo)\s+"
    r"(lunes|martes|miércoles|miercoles|jueves|viernes|sábado|sabado|domingo)\b",
    re.IGNORECASE,
)
_WEEK_RANGE_PATTERN = re.compile(
    r"^(?:esta\s+semana|(?:la\s+)?(?:próxima|proxima)\s+semana|la\s+semana\s+que\s+viene|la\s+semana\s+siguiente)$",
    re.IGNORECASE,
)
_DATE_ONLY_PATTERN = re.compile(
    r"^(?P<relative>hoy|mañana|pasado\s+mañana|"
    r"(?:(?:el\s+)?(?:este|próximo|proximo)\s+|el\s+)?"
    r"(?P<weekday>lunes|martes|miércoles|miercoles|jueves|viernes|sábado|sabado|domingo))$",
    re.IGNORECASE,
)
_TIME_PATTERN = re.compile(
    r"\ba\s+las\s+(?P<hour>\d{1,2}|una|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce)"
    r"(?::(?P<minute>\d{2}))?"
    r"(?:\s*(?P<meridiem>am|pm|de\s+la\s+mañana|de\s+la\s+tarde|de\s+la\s+noche))?\b",
    re.IGNORECASE,
)


class RelativeDateTimeResolver:
    """Resuelve expresiones españolas limitadas usando reloj y zona IANA explícitos."""

    def __init__(self, clock, timezone_name: str) -> None:
        if not callable(getattr(clock, "now", None)):
            raise ContractError("clock debe implementar now()")
        if not isinstance(timezone_name, str) or not timezone_name.strip():
            raise ContractError("se requiere una zona horaria IANA explícita")
        try:
            self._timezone = ZoneInfo(timezone_name.strip())
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ContractError("ATLAS_TIMEZONE debe ser una zona horaria IANA válida") from exc
        self.timezone_name = timezone_name.strip()
        self._clock = clock

    def resolve_date_range(self, expression: str) -> tuple[datetime, datetime]:
        """Devuelve un intervalo local semiabierto para un día o semana ISO relativa."""
        if not isinstance(expression, str) or not expression.strip():
            raise ContractError("falta la expresión temporal que se desea consultar")
        normalized = expression.strip()
        now = self._clock.now()
        if now.tzinfo is None or now.utcoffset() is None:
            raise ContractError("el reloj debe devolver un instante con zona horaria")
        local_now = now.astimezone(self._timezone)
        if _WEEK_RANGE_PATTERN.fullmatch(normalized):
            monday = local_now.date() - timedelta(days=local_now.weekday())
            folded = normalized.casefold()
            if folded == "la semana siguiente":
                monday += timedelta(days=14)
            elif folded != "esta semana":
                monday += timedelta(days=7)
            start = datetime.combine(monday, time.min, tzinfo=self._timezone)
            end = datetime.combine(monday + timedelta(days=7), time.min, tzinfo=self._timezone)
            return start, end
        match = _DATE_ONLY_PATTERN.fullmatch(normalized)
        if match is None:
            raise ContractError(
                "indica hoy, mañana, pasado mañana, un día de semana, esta semana o la próxima semana"
            )
        token = match.group("relative").casefold()
        if token == "hoy":
            target_date = local_now.date()
        elif token == "mañana":
            target_date = local_now.date() + timedelta(days=1)
        elif token == "pasado mañana":
            target_date = local_now.date() + timedelta(days=2)
        else:
            weekday = _WEEKDAYS[match.group("weekday").casefold()]
            days_ahead = (weekday - local_now.weekday()) % 7
            target_date = local_now.date() + timedelta(days=days_ahead)
        start = datetime.combine(target_date, time.min, tzinfo=self._timezone)
        end = datetime.combine(target_date + timedelta(days=1), time.min, tzinfo=self._timezone)
        return start, end

    def resolve_due_date(self, expression: str) -> datetime:
        """Resuelve un vencimiento; una fecha sin hora vence al final del día local."""
        if not isinstance(expression, str) or not expression.strip():
            raise ContractError("falta la expresión del vencimiento")
        if _TIME_PATTERN.search(expression):
            return self.resolve(expression)
        if _DATE_PATTERN.search(expression) is None:
            raise ContractError("indica una fecha relativa reconocida para el vencimiento")
        # La política explícita para fechas sin hora es 23:59 de la zona local.
        return self.resolve(f"{expression.strip()} a las 23:59")

    def resolve(self, expression: str) -> datetime:
        """Devuelve un datetime aware; rechaza expresiones incompletas o ambiguas."""
        if not isinstance(expression, str) or not expression.strip():
            raise ContractError("falta la expresión de fecha y hora")
        date_match = _DATE_PATTERN.search(expression)
        time_match = _TIME_PATTERN.search(expression)
        if date_match is None or time_match is None:
            raise ContractError(
                "indica un día relativo reconocido y una hora, por ejemplo «mañana a las nueve»"
            )

        now = self._clock.now()
        if now.tzinfo is None or now.utcoffset() is None:
            raise ContractError("el reloj debe devolver un instante con zona horaria")
        local_now = now.astimezone(self._timezone)
        date_token = date_match.group(0).casefold()
        if date_token == "hoy":
            target_date = local_now.date()
        elif date_token == "mañana":
            target_date = local_now.date() + timedelta(days=1)
        elif date_token == "pasado mañana":
            target_date = local_now.date() + timedelta(days=2)
        else:
            weekday = _WEEKDAYS[date_match.group(1).casefold()]
            days_ahead = (weekday - local_now.weekday()) % 7
            target_date = local_now.date() + timedelta(days=days_ahead)

        hour_token = time_match.group("hour").casefold()
        hour = _NUMBERS.get(hour_token, None)
        if hour is None:
            hour = int(hour_token)
        minute = int(time_match.group("minute") or "0")
        meridiem = (time_match.group("meridiem") or "").casefold()
        if minute > 59:
            raise ContractError("los minutos deben estar entre 00 y 59")
        if meridiem:
            if hour < 1 or hour > 12:
                raise ContractError("con AM/PM o mañana/tarde/noche usa una hora entre 1 y 12")
            if meridiem == "pm" or "tarde" in meridiem:
                hour = 12 if hour == 12 else hour + 12
            elif "noche" in meridiem:
                hour = 0 if hour == 12 else hour + 12
            elif hour == 12:
                hour = 0
        elif hour > 23:
            raise ContractError("la hora debe estar entre 0 y 23")

        local_naive = datetime.combine(target_date, time(hour, minute))
        first = local_naive.replace(tzinfo=self._timezone, fold=0)
        second = local_naive.replace(tzinfo=self._timezone, fold=1)
        if first.astimezone(timezone.utc).astimezone(self._timezone).replace(tzinfo=None) != local_naive:
            raise ContractError("esa hora local no existe por el cambio horario; indica otra hora")
        if first.utcoffset() != second.utcoffset():
            raise ContractError("esa hora local es ambigua por el cambio horario; usa fecha ISO con offset")
        if first <= local_now:
            if date_token == "hoy":
                raise ContractError("la hora indicada hoy ya pasó; especifica otro día")
            if date_match.group(1) is not None and target_date == local_now.date():
                target_date += timedelta(days=7)
                local_naive = datetime.combine(target_date, time(hour, minute))
                first = local_naive.replace(tzinfo=self._timezone, fold=0)
        return first
