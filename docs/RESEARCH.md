# Что известно о прототипе

## Источники и пределы выводов

[Ableton, 22 сентября 2010](https://www.ableton.com/en/press/press-archive/press-archive-amp/) связывает совместный выпуск с Softube с эпохой Live 8.2. Сверены разделы Amp из руководств [8.2, гл. 21](https://downloads.ableton.com/manuals/82/ableton_live_manual_en.pdf#page=280), [9, 22.1](https://cdn-resources.ableton.com/80bA26cPQ1hEJDFjpUKntxfqdmG3ZykO/static/manual/pdf/L9Manual_EN.pdf#page=311), [11](https://www.ableton.com/en/live-manual/11/live-audio-effect-reference/#amp) и [12, 30.1](https://www.ableton.com/en/live-manual/12/live-audio-effect-reference/#amp). В них описана физическая модель, единое управление семью трактами, отдельное устройство Cabinet. Общность управления между версиями не подтверждает совпадение отсчётов. Снималась версия Live 12.4.17 Suite.

Gain управляет предусилением. Volume относится к оконечному каскаду. В руководстве особо выделена дополнительная перегрузка при высоком Volume в Blues, Heavy и Bass. Тембровые регулировки взаимодействуют и меняют уровень перегрузки. Presence влияет на средние и высокие частоты оконечного каскада. Точные полюса, форма нелинейностей, топология обратных связей, частота внутренней обработки и код не опубликованы в изученных материалах.

|Модель|Описание Ableton своими словами|Возможный прототип|
|---|---|---|
|Clean|Британский усилитель 1960-х, канал Brilliant|Vox AC30, высокая правдоподобность семейства|
|Boost|Его канал Tremolo|Vox AC30, конкретная ревизия неизвестна|
|Blues|Яркий усилитель 1970-х для кантри, рока и блюза|Fender Twin Reverb Silverface, гипотеза|
|Rock|Известная 45-ваттная модель 1960-х|Marshall JTM45, вероятное семейство|
|Lead|Канал Modern мощного high gain|Mesa/Boogie Rectifier, гипотеза|
|Heavy|Канал Vintage того же усилителя|То же семейство, ревизия неизвестна|
|Bass|Редкая PA-система 1970-х с выраженной перегрузкой|Марка и ревизия не установлены|

Проверены доступность и назначение [архивной схемы AC30](https://www.voxshowroom.com/ct/schematics/ac30.pdf), [схем JTM45](https://www.drtube.com/marshall-jtm45/), [схемы Twin Reverb 100](https://www.schematicheaven.net/fenderamps/twin_reverb_sf_100_schem.pdf) и [истории Rectifier от производителя](https://legacy.mesaboogie.com/amplitudes/2010/June/mesa-employee-spotlight-john-marshall-and-the-evolution-of-the-recto-reign-part-2.html). Названия каналов и эпоха сужают круг кандидатов. Установить по ним номиналы конкретных экземпляров и устройство DSP невозможно. Никакие схемы, пресеты или иллюстрации производителей в пакет не включены.

[История усилителей Softube](https://www.softube.com/us/user-manuals/amplifiers) указывает на исследования ламповых усилителей и Vintage Amp Room с 2007 года, затем Bass и Metal Amp Room и более позднюю платформу Amp Room. См. также [обзор 2007 года](https://www.soundonsound.com/reviews/softube-vintage-amp-room), [интервью Sound On Sound](https://www.soundonsound.com/music-business/softube-modelling-hardware-software), руководства [Bass](https://www.softube.com/user-manuals/bass-amp-room), [Metal](https://cdn.softube.com/us/user-manuals/metal-amp-room) и [Bass Suite](https://www.softube.com/us/user-manuals/amp-room-bass-suite). Опыт компании в моделировании отдельных звеньев аналоговых трактов и более ранние продукты делают технологическую преемственность правдоподобной. Свидетельств передачи алгоритмов конкретного Amp Room в Amp и подтверждения исторического прототипа Bass там не найдено.

## Выбор модели

Сопоставлены [описание пассивных темброблоков Yeh и Smith](https://www.dafx.de/paper-archive/2006/papers/p_001.pdf), [Faust / Guitarix](https://faustlibraries.grame.fr/libs/tonestacks/), [chowdsp_wdf](https://github.com/Chowdhury-DSP/chowdsp_wdf), [блочная идентификация усилителей DAFx](https://www.dafx.de/paper-archive/details/Vbz-fSagQBocRJGPBog3qA) и подход [Neural Amp Modeler](https://github.com/sdatkinson/NeuralAmpModelerCore). Эти работы использованы как ориентиры. Код этих проектов не включён.

При известных схемах уместны решатель нелинейной системы в пространстве состояний и волновые цифровые фильтры. Здесь номиналы и даже ревизии неизвестны, а целью является выход цифрового устройства. Одной статической нелинейности Hammerstein недостаточно для различного ограничения полос до и после перегрузки. Предпочтение отдано каскадной модели Винера — Гаммерштейна. Её линейные звенья реализованы устойчивыми рекуррентными системами с памятью. Их параметры и асимметрия перегрузки определены по парам вход–выход. Отдельные модели имеют собственные матрицы управления, смещения, спектральные и нелинейные характеристики. Для четырёх подтверждённых режимов введена отдельная выходная кривая Volume. Остальные три меняют возбуждение оконечного каскада. Связь между Gain, тембром и динамикой обучается совместно.

Наблюдаемый спад около 19 кГц и фазу приближает пара эллиптических фильтров 9-го порядка. Оценка по форме спада и гладкости остатка фазы находится в lab/oversampling.py. Это инженерный выбор nAmp. Прямых данных о внутренней частоте и схеме ресэмплера Softube нет. Модель не идентифицирует физические лампы или транзисторы. Отдельных явных моделей просадки питания, гистерезиса, кабинета и микрофонов нет. Компрессия и интермодуляция возникают в самом каскаде. Выделить предполагаемые дополнительные механизмы из этих наблюдений однозначно нельзя.
