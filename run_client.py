"""
Запуск клиента
"""
import sys
import os

# Добавить корневую директорию в путь
sys.path.insert(0, os.path.dirname(__file__))

if __name__ == "__main__":
    from client.agent import Agent
    import asyncio
    asyncio.run(Agent().run())

