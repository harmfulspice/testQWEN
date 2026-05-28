# SQLite Database Viewer for Flask

Веб-приложение для просмотра и редактирования SQLite баз данных с графическим интерфейсом на Flask.

## Возможности

- 📁 Загрузка SQLite файлов (.db, .sqlite, .sqlite3)
- 📊 Просмотр таблиц с пагинацией
- ✏️ Редактирование, добавление и удаление записей
- 🔍 Выполнение произвольных SQL запросов
- 📥 Экспорт данных таблиц в CSV
- 📐 Просмотр структуры базы данных
- 🔌 Легкая интеграция в существующие Flask приложения

## Установка

```bash
pip install -r requirements.txt
```

## Использование

### Как standalone приложение

```python
from sqlite_viewer import create_app

app = create_app({
    'SECRET_KEY': 'your-secret-key',
    'UPLOAD_FOLDER': 'uploads'
})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
```

### Интеграция в существующее Flask приложение

```python
from flask import Flask
from sqlite_viewer import create_sqlite_blueprint

app = Flask(__name__)
app.secret_key = 'your-secret-key'

# Создаем и регистрируем blueprint
sqlite_bp = create_sqlite_blueprint(
    name='sqlite_viewer',
    SQLITE_VIEWER_MAX_ROWS=500  # Максимальное количество строк для отображения
)
app.register_blueprint(sqlite_bp, url_prefix='/sqlite')

# Теперь интерфейс доступен по адресу http://localhost:5000/sqlite
```

## API

### Функции

#### `create_app(config=None)`
Создает standalone Flask приложение для управления SQLite базами данных.

**Параметры:**
- `config` (dict, optional): Словарь конфигурации

**Возвращает:**
- Flask application instance

#### `create_sqlite_blueprint(name='sqlite_viewer', **kwargs)`
Создает Flask blueprint для интеграции в существующее приложение.

**Параметры:**
- `name` (str): Имя для blueprint
- `**kwargs`: Дополнительные опции конфигурации:
  - `SQLITE_VIEWER_MAX_ROWS`: Максимум строк для отображения (по умолчанию 1000)
  - `SQLITE_VIEWER_ALLOWED_EXTENSIONS`: Разрешенные расширения файлов
  - `SQLITE_VIEWER_UPLOAD_FOLDER`: Папка для загруженных файлов

**Возвращает:**
- Flask Blueprint instance

## Конфигурация

| Параметр | По умолчанию | Описание |
|----------|--------------|----------|
| `SQLITE_VIEWER_MAX_ROWS` | 1000 | Максимальное количество строк для отображения |
| `SQLITE_VIEWER_ALLOWED_EXTENSIONS` | ['.db', '.sqlite', '.sqlite3'] | Разрешенные расширения файлов |
| `SQLITE_VIEWER_UPLOAD_FOLDER` | 'uploads' | Папка для загруженных файлов |

## Маршруты

| Маршрут | Метод | Описание |
|---------|-------|----------|
| `/` | GET | Главная страница |
| `/upload` | POST | Загрузка базы данных |
| `/open` | POST | Открытие базы данных по пути |
| `/database/<path:db_path>/table/<table_name>` | GET | Просмотр таблицы |
| `/database/<path:db_path>/table/<table_name>/edit` | POST | Редактирование записи |
| `/database/<path:db_path>/query` | GET, POST | Выполнение SQL запросов |
| `/database/<path:db_path>/export/<table_name>` | GET | Экспорт таблицы в CSV |
| `/database/<path:db_path>/structure` | GET | Просмотр структуры БД |

## Примеры

### Просмотр конкретной таблицы

```
GET /database/path/to/database.db/table/users?page=1&limit=50
```

### Выполнение SQL запроса

```python
import requests

response = requests.post(
    'http://localhost:5000/database/path/to/db.db/query',
    data={'query': 'SELECT * FROM users WHERE age > 25'}
)
```

## Безопасность

⚠️ **Важно:** Приложение позволяет выполнять произвольные SQL запросы. 
Не используйте в production без дополнительной аутентификации и авторизации!

Рекомендации:
- Добавьте middleware для проверки прав доступа
- Ограничьте доступ к определенным директориям
- Используйте HTTPS в production
- Настройте CORS при необходимости

## Требования

- Python 3.8+
- Flask >= 2.0.0
- pandas >= 1.3.0

## Лицензия

MIT
