#include <libcrashreporter-gui/CrashReporter.h>

// Links the dialog's meta-object, without a QApplication to show it.
const void *crashReporterDialogMetaObject()
{
    return &CrashReporter::staticMetaObject;
}
