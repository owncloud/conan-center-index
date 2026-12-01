#include <libcrashreporter-handler/Handler.h>

#include <QCoreApplication>
#include <QDir>

#include <cstdlib>

// In gui.cpp: Handler.h's namespace CrashReporter and CrashReporter.h's class CrashReporter do not
// go into one translation unit (the client keeps them apart too).
const void *crashReporterDialogMetaObject();

int main(int argc, char **argv)
{
    QCoreApplication app(argc, argv);
    // Installs the breakpad exception handler and removes it again.
    auto *handler = new CrashReporter::Handler(QDir::tempPath(), true, QStringLiteral("crash_reporter"));
    delete handler;
    return crashReporterDialogMetaObject() ? EXIT_SUCCESS : EXIT_FAILURE;
}
