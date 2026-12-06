try:
    from krita import DockWidgetFactory, DockWidgetFactoryBase, Krita
except ImportError:  # imported outside Krita, e.g. by the tests
    Krita = None

if Krita is not None:
    from .docker import ShortcutViewerDocker

    Krita.instance().addDockWidgetFactory(
        DockWidgetFactory("shortcutViewer", DockWidgetFactoryBase.DockRight, ShortcutViewerDocker))
