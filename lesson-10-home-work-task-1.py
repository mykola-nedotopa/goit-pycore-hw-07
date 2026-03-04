from __future__ import annotations

from collections import UserDict, defaultdict
from datetime import date, datetime, timedelta
from functools import wraps
from typing import Any, Optional


# Допоміжні функції / декоратори
def input_error(func):
    """
    Декоратор для обробки типових помилок вводу в обробниках команд.
    Повертає повідомлення користувачу замість винятку.
    """

    @wraps(func)
    def wrapper(*args, **kwargs) -> str:
        try:
            return func(*args, **kwargs)
        except IndexError:
            return "Недостатньо аргументів."
        except KeyError:
            return "Контакт не знайдено."
        except ValueError as e:
            return str(e)

    return wrapper


def parse_input(user_input: str) -> tuple[str, ...]:
    """
    Розбиває введення користувача на команду та аргументи.
    Формат дозволяє писати: command, *args = parse_input(user_input)
    """
    parts = user_input.strip().split()
    if not parts:
        return ("",)
    command = parts[0].lower()
    args = parts[1:]
    return (command, *args)


# Основні класи
class Field:
    def __init__(self, value: Any):
        self.value = value

    def __str__(self) -> str:
        return str(self.value)


class Name(Field):
    def __init__(self, value: str):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Ім'я має бути непорожнім рядком")
        super().__init__(value.strip())


class Phone(Field):
    def __init__(self, value: str):
        if not isinstance(value, str):
            raise ValueError("Телефон має бути рядком")

        digits = value.strip()
        if not digits.isdigit() or len(digits) != 10:
            raise ValueError("Номер телефону має містити рівно 10 цифр")

        super().__init__(digits)


class Birthday(Field):
    """
    Зберігає дату народження як datetime.date.
    Формат вводу: DD.MM.YYYY
    """

    def __init__(self, value: str):
        if not isinstance(value, str):
            raise ValueError("Некоректний формат дати. Використовуйте DD.MM.YYYY")

        raw = value.strip()
        try:
            parsed = datetime.strptime(raw, "%d.%m.%Y").date()
        except ValueError as e:
            raise ValueError("Некоректний формат дати. Використовуйте DD.MM.YYYY") from e

        super().__init__(parsed)

    @property
    def date_value(self) -> date:
        return self.value

    def __str__(self) -> str:
        return self.date_value.strftime("%d.%m.%Y")


class Record:
    def __init__(self, name: str):
        self.name = Name(name)
        self.phones: list[Phone] = []
        self.birthday: Optional[Birthday] = None  # необов’язкове поле, лише одне значення

    def add_phone(self, phone: str) -> None:
        # Валідація відбувається у Phone(...)
        self.phones.append(Phone(phone))

    def remove_phone(self, phone: str) -> None:
        phone = str(phone).strip()
        for i, p in enumerate(self.phones):
            if p.value == phone:
                self.phones.pop(i)
                return

    def edit_phone(self, old_phone: str, new_phone: str) -> None:
        old_phone = str(old_phone).strip()
        new_phone_obj = Phone(new_phone)  # валідація нового номера

        for i, p in enumerate(self.phones):
            if p.value == old_phone:
                self.phones[i] = new_phone_obj
                return

        raise ValueError("Старий номер не знайдено")

    def find_phone(self, phone: str) -> Optional[Phone]:
        phone = str(phone).strip()
        for p in self.phones:
            if p.value == phone:
                return p
        return None

    def add_birthday(self, birthday_str: str) -> None:
        # Валідація відбувається у Birthday(...)
        self.birthday = Birthday(birthday_str)

    def __str__(self) -> str:
        phones_str = "; ".join(p.value for p in self.phones) if self.phones else "—"
        birthday_str = str(self.birthday) if self.birthday else "—"
        return f"Contact name: {self.name.value}, phones: {phones_str}, birthday: {birthday_str}"


class AddressBook(UserDict):
    def add_record(self, record: Record) -> None:
        self.data[record.name.value] = record

    def find(self, name: str) -> Optional[Record]:
        key = str(name).strip()
        return self.data.get(key)

    def delete(self, name: str) -> None:
        key = str(name).strip()
        self.data.pop(key, None)

    @staticmethod
    def _safe_birthday_in_year(bday: date, year: int) -> date:
        """
        Повертає дату народження у вказаному році.
        Враховує 29 лютого: у невисокосному році замінює на 28 лютого.
        """
        try:
            return date(year, bday.month, bday.day)
        except ValueError:
            # Найпоширеніший крайовий випадок: 29 лютого у невисокосному році
            if bday.month == 2 and bday.day == 29:
                return date(year, 2, 28)
            raise

    def get_upcoming_birthdays(self, days_ahead: int = 7) -> list[dict[str, str]]:
        """
        Повертає список словників:
        [{"name": <ім'я>, "congratulation_date": "DD.MM.YYYY"}, ...]

        Логіка:
        - Шукає ДН у межах наступних `days_ahead` днів (включно із сьогодні).
        - Якщо ДН припадає на суботу/неділю — переносить привітання на понеділок.
        """
        today = date.today()
        end_date = today + timedelta(days=days_ahead)

        result: list[dict[str, str]] = []

        for record in self.data.values():
            if record.birthday is None:
                continue

            bday = record.birthday.date_value

            # Визначаємо ДН у поточному році (або в наступному, якщо вже минув)
            bday_this_year = self._safe_birthday_in_year(bday, today.year)
            if bday_this_year < today:
                bday_this_year = self._safe_birthday_in_year(bday, today.year + 1)

            # Перевіряємо "фактичну" дату ДН у вікні (до переносу з вихідних)
            if today <= bday_this_year <= end_date:
                congratulation_date = bday_this_year

                # Переносимо привітання з вихідних на понеділок
                if congratulation_date.weekday() == 5:  # субота
                    congratulation_date += timedelta(days=2)
                elif congratulation_date.weekday() == 6:  # неділя
                    congratulation_date += timedelta(days=1)

                result.append(
                    {
                        "name": record.name.value,
                        "congratulation_date": congratulation_date.strftime("%d.%m.%Y"),
                    }
                )

        # Сортуємо за датою привітання
        result.sort(
            key=lambda item: datetime.strptime(item["congratulation_date"], "%d.%m.%Y").date()
        )
        return result


# Обробники команд
@input_error
def add_contact(args: list[str], book: AddressBook) -> str:
    if len(args) < 2:
        raise ValueError("Вкажіть ім'я та телефон, будь ласка.")

    name, phone = args[0], args[1]

    record = book.find(name)
    message = "Контакт оновлено."

    if record is None:
        record = Record(name)
        book.add_record(record)
        message = "Контакт додано."

    record.add_phone(phone)
    return message


@input_error
def change_contact(args: list[str], book: AddressBook) -> str:
    if len(args) < 3:
        raise ValueError("Вкажіть ім'я, старий телефон і новий телефон, будь ласка.")

    name, old_phone, new_phone = args[0], args[1], args[2]

    record = book.find(name)
    if record is None:
        raise KeyError

    record.edit_phone(old_phone, new_phone)
    return "Телефон змінено."


@input_error
def show_phone(args: list[str], book: AddressBook) -> str:
    if len(args) < 1:
        raise ValueError("Вкажіть ім'я, будь ласка.")

    name = args[0]
    record = book.find(name)
    if record is None:
        raise KeyError

    if not record.phones:
        return "Телефони відсутні."

    return "; ".join(p.value for p in record.phones)


@input_error
def show_all(book: AddressBook) -> str:
    if not book.data:
        return "Контактів немає."

    return "\n".join(str(record) for record in book.data.values())


@input_error
def add_birthday(args: list[str], book: AddressBook) -> str:
    if len(args) < 2:
        raise ValueError("Вкажіть ім'я та дату народження (DD.MM.YYYY), будь ласка.")

    name, bday_str = args[0], args[1]

    record = book.find(name)
    if record is None:
        raise KeyError

    record.add_birthday(bday_str)
    return "Дату народження додано."


@input_error
def show_birthday(args: list[str], book: AddressBook) -> str:
    if len(args) < 1:
        raise ValueError("Вкажіть ім'я, будь ласка.")

    name = args[0]
    record = book.find(name)
    if record is None:
        raise KeyError

    if record.birthday is None:
        return "Дата народження для цього контакту не задана."

    return str(record.birthday)


@input_error
def birthdays(book: AddressBook) -> str:
    upcoming = book.get_upcoming_birthdays()
    if not upcoming:
        return "Немає днів народження впродовж наступних 7 днів."

    grouped: dict[str, list[str]] = defaultdict(list)
    for item in upcoming:
        grouped[item["congratulation_date"]].append(item["name"])

    # Красивий вивід: одна дата = один рядок
    lines: list[str] = []
    for date_str in sorted(
        grouped.keys(),
        key=lambda d: datetime.strptime(d, "%d.%m.%Y").date(),
    ):
        names = ", ".join(sorted(grouped[date_str]))
        lines.append(f"{date_str}: {names}")

    return "\n".join(lines)


# Головний цикл програми
def main() -> None:
    book = AddressBook()
    print("Ласкаво просимо до бота-помічника!")

    while True:
        user_input = input("Введіть команду: ").strip()
        command, *args = parse_input(user_input)

        if not command:
            # Порожній ввід — просто очікуємо наступну команду
            continue

        if command in ["close", "exit"]:
            print("До побачення!")
            break

        elif command == "hello":
            print("Чим можу допомогти?")

        elif command == "add":
            print(add_contact(args, book))

        elif command == "change":
            print(change_contact(args, book))

        elif command == "phone":
            print(show_phone(args, book))

        elif command == "all":
            print(show_all(book))

        elif command == "add-birthday":
            print(add_birthday(args, book))

        elif command == "show-birthday":
            print(show_birthday(args, book))

        elif command == "birthdays":
            print(birthdays(book))

        else:
            print("Невірна команда.")


if __name__ == "__main__":
    main()