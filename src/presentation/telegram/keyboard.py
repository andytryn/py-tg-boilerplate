from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


class InlineKeyboard:
    def __init__(self) -> None:
        self.rows: list[list[InlineKeyboardButton]] = [[]]

    def text(self, label: str, callback_data: str) -> "InlineKeyboard":
        self.rows[-1].append(InlineKeyboardButton(text=label, callback_data=callback_data))
        return self

    def row(self) -> "InlineKeyboard":
        if self.rows[-1]:
            self.rows.append([])
        return self

    def build(self) -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup(inline_keyboard=[row for row in self.rows if row])
