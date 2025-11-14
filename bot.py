import asyncio
from aiogram import Bot, Dispatcher, F, Router
from aiogram.types import Message
from aiogram.filters import CommandStart
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from openai import AsyncOpenAI

# Конфигурационные токены
AI_TOKEN = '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'
TG_TOKEN = '8412252357:AAHMkFfMPZYILl9SANkORVHYEG25DHCwuJI'

# Инициализация клиента OpenAI
client = AsyncOpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=AI_TOKEN,
)

# Роутер и состояния
router = Router()

class Gen(StatesGroup):
    wait = State()

# Функция для разбивки длинного текста на части
def split_text(text: str, max_length: int = 4096) -> list[str]:
    """Разбивает текст на части не длиннее max_length символов"""
    if len(text) <= max_length:
        return [text]
    
    parts = []
    while text:
        if len(text) <= max_length:
            parts.append(text)
            break
        
        # Ищем последний перенос строки в пределах лимита
        split_pos = text.rfind('\n', 0, max_length)
        if split_pos == -1:
            # Если переносов строк нет, разбиваем по последнему пробелу
            split_pos = text.rfind(' ', 0, max_length)
        if split_pos == -1:
            # Если и пробелов нет, просто обрезаем
            split_pos = max_length
        
        parts.append(text[:split_pos])
        text = text[split_pos:].lstrip()
    
    return parts

# Функция генерации ответа от нейросети
async def ai_generate(text: str):
    try:
        completion = await client.chat.completions.create(
            model='deepseek/deepseek-chat-v3.1',
            messages=[
                {
                    "role": "user",
                    "content": text
                }
            ],
            max_tokens=1000  # Ограничиваем максимальное количество токенов
        )
        print(f"Generated response with {completion.usage.total_tokens} tokens")
        return completion.choices[0].message.content
    except Exception as e:
        print(f"Error in AI generation: {e}")
        return f"Произошла ошибка при генерации ответа: {str(e)}"

# Обработчики сообщений
@router.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer('Добро пожаловать, напишите ваш запрос.')

@router.message(Gen.wait)
async def stop_flood(message: Message):
    await message.answer('Подождите, ваш запрос обрабатывается.')

@router.message(F.text)
async def generating(message: Message, state: FSMContext):
    await state.set_state(Gen.wait)
    
    try:
        # Показываем, что бот печатает
        await message.bot.send_chat_action(message.chat.id, "typing")
        
        response = await ai_generate(message.text)
        
        if response:
            # Разбиваем длинный ответ на части
            text_parts = split_text(response)
            
            # Отправляем первую часть с пометкой о продолжении
            if len(text_parts) > 1:
                await message.answer(f"{text_parts[0]}\n\n[1/{len(text_parts)}]")
                
                # Отправляем остальные части с задержкой
                for i, part in enumerate(text_parts[1:], 2):
                    await asyncio.sleep(0.5)  # Небольшая задержка между сообщениями
                    await message.answer(f"{part}\n\n[{i}/{len(text_parts)}]")
            else:
                await message.answer(response)
        else:
            await message.answer("Не удалось получить ответ от нейросети.")
            
    except Exception as e:
        print(f"Error in generating handler: {e}")
        await message.answer("Произошла ошибка при обработке вашего запроса.")
    
    finally:
        await state.clear()

# Основная функция
async def main():
    bot = Bot(token=TG_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())