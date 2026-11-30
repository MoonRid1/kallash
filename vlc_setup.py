import os


def setup_vlc():
    """Настройка VLC для работы из локальной папки проекта."""

    # Путь к папке с VLC библиотеками (рядом с этим файлом)
    base_path = os.path.dirname(os.path.abspath(__file__))
    vlc_path = os.path.join(base_path, 'vlc_lib')

    if not os.path.exists(vlc_path):
        print(f"⚠️ Папка VLC не найдена: {vlc_path}")
        print("Убедитесь, что папка 'vlc_lib' существует и содержит libvlc.dll")
        return None

    # Добавляем путь к DLL в системную переменную PATH
    os.environ['PATH'] = vlc_path + os.pathsep + os.environ.get('PATH', '')

    # Указываем путь к плагинам
    plugins_path = os.path.join(vlc_path, 'plugins_src')
    if os.path.exists(plugins_path):
        os.environ['VLC_PLUGIN_PATH'] = plugins_path

    # Импортируем vlc после настройки путей
    import vlc

    # Создаём экземпляр с параметрами
    args = [
        '--no-video-title-show',  # не показывать название видео
        '--no-osd',  # не показывать экранные сообщения
        f'--plugin-path={plugins_path}'
    ]

    instance = vlc.Instance(args)
    return instance


# Создаём глобальный экземпляр при импорте
vlc_instance = setup_vlc()