# nAmp 1.0.0 · by ny1u

Гитарный усилитель для моно и стереодорожек. Семь моделей от Clean до Heavy и Bass, регулировки предусиления и оконечного каскада, эквалайзер, Presence и параллельное смешивание. Заявленная задержка — 0 сэмплов. Для работы достаточно DAW с поддержкой VST3. Все коэффициенты и шрифт встроены в плагин.

![Окно nAmp](docs/editor.png)

[Установка Windows](win/Установка.md) · [Windows installation](win/INSTALL.md) · [Релиз 1.0.0](docs/RELEASE.md) · [Измерения 0.5.0](docs/REPORT.md) · [Методика](lab/README.md)

Это первый стабильный выпуск для Windows x64. Новые экземпляры открываются в минимальном размере 432 × 234. Обработка, идентификаторы параметров и формат состояния сохранены с 0.5.0. Модели настроены по измерениям Amp в Live 12.4.17 Suite. На отдельных настройках, особенно при сильной перегрузке Boost, звучание отличается. Подробности в [таблицах](docs/COMPARISON.md) и [исследовании](docs/RESEARCH.md).

## Установка

**Windows x64.** Закройте DAW. Запустите nAmp-Windows-x64-Setup.exe, выберите русский или английский язык и папку VST3, которую сканирует хост. Обычный путь — `C:\Program Files\Common Files\VST3`. Укажите родительскую папку, без nAmp.vst3 в конце. Для удаления используйте список установленных приложений Windows. Установщик без цифровой подписи.

**Вручную.** Распакуйте nAmp-Windows-x64-Manual.zip. Скопируйте всю папку `nAmp.vst3` вместе с Contents в папку VST3. Оставьте одну версию плагина в путях сканирования. Для удаления ручной установки закройте хост и удалите скопированный пакет.

После установки обновите список плагинов в DAW. В Live используйте сканирование VST3 в настройках Plug-Ins, в FL Studio откройте Manage plugins и запустите поиск. Добавьте **ny1u / nAmp** как аудиоэффект. В стандартном режиме возможны пики выше 0 dBFS. При сильном перегрузе Boost возможно смещение среднего уровня. На высоких значениях Bass в модели Rock обратите внимание на постоянную составляющую входа. Оставьте запас уровня на выходе. Эмуляция кабинета в nAmp отсутствует.

## Управление

| Параметр | ID | Диапазон | При загрузке |
|---|---|---|---|
| Amp Type | model | Clean · Boost · Blues · Rock · Lead · Heavy · Bass | Blues |
| Gain | gain | 0–10 | 5 |
| Bass, Middle, Treble | bass, middle, treble | 0–10 | 5 |
| Presence | presence | 0–10 | 5 |
| Volume | volume | 0–10 | 9 |
| Dry/Wet | mix | 0–100 % (внутри 0–1) | 100 % |
| Output | output | Mono, Dual | Mono |
| Bypass в хосте | bypass | выкл., вкл. | выкл. |

Кнопки выбора модели сохраняют положения ручек. Gain задаёт возбуждение предусилителя. Тембр и Presence влияют на спектр и перегрузку. В Blues, Heavy и Bass Volume также меняет характер насыщения. Mono подаёт полусумму каналов в один тракт, Dual обрабатывает их раздельно. Сухая часть остаётся стереофонической. В центре Dry/Wet обе составляющие получают по −3,01 дБ.

Перетаскивайте ручку вверх или вниз, удерживайте Shift для точной настройки, используйте колесо. Щелчок по значению или правая кнопка открывает числовой ввод с запятой или точкой. Двойной щелчок по ручке восстанавливает исходное значение. Размер окна меняется за угол с сохранением пропорций. Ширина 432–1530, исходный размер 432 × 234. Размер и параметры сохраняются в состоянии экземпляра. Подпись by ny1u открывает [страницу автора](https://t.me/ny1u2007).

## Сборка из корня проекта

Нужны CMake 3.22+, Git, компилятор C++20 и [JUCE 9.0.7](https://github.com/juce-framework/JUCE/tree/9.0.7). CMake запрашивает этот тег автоматически. Для автономной сборки добавьте к первой команде `-DJUCE_DIR="D:/deps/JUCE"` с путём к локальному checkout. Коэффициенты уже в src/Model.h. Для работы плагина и сборки C++ не нужны Live, Python, CUDA или внешние файлы модели.

### Windows 10/11 x64

Visual Studio 2022 с Desktop development with C++ и Windows SDK. В PowerShell выполните

```powershell
cmake -S . -B build -G "Visual Studio 17 2022" -A x64
cmake --build build --config Release --parallel 3
ctest --test-dir build -C Release --output-on-failure
```

Готовый пакет — `build/nAmp_artefacts/Release/VST3/nAmp.vst3`. Автоматического копирования в системную папку нет. Для создания полного дистрибутива дополнительно нужны Python 3, Inno Setup 6 с русским языковым файлом и csc из .NET Framework 4.x. Из корня проекта после сборки выполните

```powershell
python lab/package.py --stage
.\win\build.ps1
python lab/package.py
```

В `dist/Windows-x64` находятся установщик, архив Manual, инструкции, изображения и SHA256SUMS. В `dist` также создаются общий архив nAmp-Windows-x64.zip, исходники nAmp-source.zip и SHA256SUMS.txt. После изменения пакета пересоберите установщик. Проверьте комплект командой `python lab/audit.py` из рабочей копии Git. Для теста копирования файлов без регистрации в Windows выполните `.\win\verify.ps1`. Скрипт собирает отдельный тестовый установщик и проверяет обе локализации в build/windows-installer.

Для автономной сборки с архивом JUCE-9.0.7-source.zip извлеките JUCE-9.0.7 и передайте путь к этой папке через JUCE_DIR. Для получения такого архива из соответствующего клона JUCE используйте `git archive --format=zip --prefix=JUCE-9.0.7/ --output=JUCE-9.0.7-source.zip ae9ad0d7bc5f7a96d11c69b23c1560132aadb99a` в папке JUCE. Поместите архив в dist до упаковки, чтобы включить его в список контрольных сумм.

### macOS Apple Silicon

[Сценарий GitHub Actions](.github/workflows/macos.yml) запускается вручную через Actions → nAmp Apple Silicon → Run workflow. Для macOS 12+ предусмотрены VST3 и Audio Unit, отдельные ZIP, общий архив Manual и установщик PKG с выбором форматов. Сценарий проверяет пакеты, подписи, архитектуру, установку на одноразовом хосте, auval, Steinberg validator и pluginval. Готовые файлы после успешной сборки находятся в артефакте nAmp-macOS-arm64. [Установка](mac/Установка.md) · [Installation](mac/INSTALL.md).

Для локальной сборки на Apple Silicon с Xcode и Ninja выполните

```sh
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_ARCHITECTURES=arm64 -DCMAKE_OSX_DEPLOYMENT_TARGET=12.0
cmake --build build --target nAmp_VST3 nAmp_AU amp_test editor_test --parallel 3
ctest --test-dir build --output-on-failure
mkdir -p report
bash mac/prepare.sh
bash mac/package.sh
```

По умолчанию подпись ad hoc. Запуск на Mac и нотариальное заверение Apple для этого выпуска не проводились.

## Публикация

Код nAmp распространяется под AGPL-3.0-only. См. [LICENSE](LICENSE), [COPYING.txt](COPYING.txt), [уведомления о зависимостях](THIRD_PARTY_NOTICES.md). Использованы AGPL-вариант JUCE, VST3 SDK в составе JUCE под MIT и Google Sans Flex под SIL OFL 1.1. При распространении бинарников обеспечьте доступ к полным соответствующим исходникам, включая используемую версию зависимостей и сценарии сборки. Архив исходников содержит проект и ссылку на точный тег JUCE. Сам checkout JUCE в архив не включён.

nAmp — независимый проект ny1u. Названия сторонних продуктов обозначают эталоны и совместимость. Проекты Live, FL Studio, аудиозаписи и файлы сторонних программ не входят в дистрибутив.
