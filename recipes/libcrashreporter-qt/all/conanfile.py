from conan import ConanFile
from conan.errors import ConanInvalidConfiguration
from conan.tools.apple import is_apple_os
from conan.tools.build import check_min_cppstd
from conan.tools.cmake import CMake, CMakeDeps, CMakeToolchain, cmake_layout
from conan.tools.files import copy, get, load, replace_in_file, rmdir, save
from conan.tools.gnu import PkgConfigDeps
import os


# 2.1: CMakeDeps honours cmake_config_version_compat set by the consumer (generate()).
required_conan_version = ">=2.1"
class LibCrashReporterQtConan(ConanFile):
    name = "libcrashreporter-qt"
    description = "Qt crash handler and crash reporter dialog built on Google Breakpad."
    topics = ("qt", "crash-reporter", "breakpad")
    # libcrashreporter-qt itself (LGPL), and the Breakpad sources that macOS and Windows build into the
    # package: BSD-3-Clause, plus the Unicode license (convert_UTF.cc) on macOS. Since 34338500 upstream
    # builds a BSD stub instead of Breakpad's APSL-2.0 breakpad_nlist_64.cc. On Linux Breakpad comes from
    # the breakpad package, which declares its own.
    license = ("LGPL-2.1-or-later", "BSD-3-Clause", "Unicode-DFS-2015")
    homepage = "https://github.com/owncloud/libcrashreporter-qt"
    url = "https://github.com/conan-io/conan-center-index"

    # Upstream builds its libraries STATIC, whatever BUILD_SHARED_LIBS says.
    package_type = "static-library"
    settings = "os", "arch", "compiler", "build_type"
    options = {
        "fPIC": [True, False],
    }
    default_options = {
        "fPIC": True,
    }

    implements = ["auto_shared_fpic"]

    def layout(self):
        cmake_layout(self, src_folder="src")

    def validate(self):
        # Qt 6 needs C++17; upstream's CMAKE_CXX_STANDARD 14 is removed in source().
        check_min_cppstd(self, 17)
        # Upstream's CMakeLists.txt knows these three: Linux with the breakpad package, macOS and
        # Windows with the bundled sources, for an MSVC-style toolchain (msvc or clang-cl): with MinGW
        # upstream links pthread and mingwex, which package_info() does not declare.
        if self.settings.os not in ("Linux", "Macos", "Windows"):
            raise ConanInvalidConfiguration(f"{self.ref} supports Linux, macOS and Windows only")
        if self.settings.os == "Windows" and not (self.settings.compiler == "msvc"
                                                 or self.settings.get_safe("compiler.runtime")):
            raise ConanInvalidConfiguration(f"{self.ref} supports MSVC and clang-cl only on Windows, not MinGW")
        qt_options = self.dependencies["qt"].options
        if not (qt_options.gui and qt_options.widgets):
            raise ConanInvalidConfiguration(f'{self.ref} requires -o="qt/*:gui=True" and -o="qt/*:widgets=True"')

    def requirements(self):
        self.requires("qt/[>=6.7 <7]", transitive_headers=True, transitive_libs=True)
        # find_package(ECM NO_MODULE): KDEInstallDirs and KDECompilerSettings, for the build only;
        # not visible, so that consumers' CMakeDeps configs do not look for it.
        self.requires("extra-cmake-modules/[>=5.50 <7]", visible=False)
        if self.settings.os == "Linux":
            # pkg_check_modules(... breakpad breakpad-client); macOS and Windows build the bundled
            # breakpad sources instead.
            self.requires("breakpad/cci.20210521")

    def build_requirements(self):
        self.tool_requires("cmake/[>=3.21 <4]")
        if self.settings.os == "Linux" and not self.conf.get("tools.gnu:pkg_config", check_type=str):
            self.tool_requires("pkgconf/[>=2.2 <3]")

    def source(self):
        get(self, **self.conan_data["sources"][self.version]["libcrashreporter-qt"], strip_root=True)
        get(self, **self.conan_data["sources"][self.version]["breakpad"], strip_root=True,
            destination=os.path.join(self.source_folder, "3rdparty", "breakpad", "google-breakpad"))
        replace_in_file(self, os.path.join(self.source_folder, "CMakeLists.txt"), "set(CMAKE_CXX_STANDARD 14)", "")

    def generate(self):
        tc = CMakeToolchain(self)
        # dr.konqi integration: GPL, and Linux only.
        tc.cache_variables["ENABLE_GPL_CODE"] = False
        tc.cache_variables["ENABLE_CRASH_REPORTER"] = True
        # KDEInstallDirs picks lib64 on some Linux distributions; package_info() expects lib.
        tc.cache_variables["KDE_INSTALL_LIBDIR"] = "lib"
        # Upstream calls project() before cmake_minimum_required(), so CMP0091 is still unset when
        # project() reads conan_toolchain.cmake, whose MSVC runtime block requires it to be NEW. A file
        # in CMAKE_PROJECT_<name>_INCLUDE_BEFORE runs before project() enables the languages and reads
        # the toolchain, in project()'s own policy scope (unlike include()); upstream's
        # cmake_minimum_required(VERSION 3.16) sets the same policy later. The project-specific variable
        # leaves CMAKE_PROJECT_INCLUDE_BEFORE to the consumer.
        policy_file = os.path.join(self.generators_folder, "libcrashreporter-qt-policies.cmake")
        save(self, policy_file, "cmake_policy(SET CMP0091 NEW)\n")
        tc.cache_variables["CMAKE_PROJECT_libcrashreporter-qt_INCLUDE_BEFORE"] = policy_file.replace("\\", "/")
        tc.generate()

        deps = CMakeDeps(self)
        # Upstream asks for find_package(QT 5.15 NAMES Qt6 Qt5 ...). Qt's own Qt6ConfigVersion.cmake
        # accepts any older request; the one CMakeDeps writes accepts the same major version only.
        deps.set_property("qt", "cmake_config_version_compat", "AnyNewerVersion")
        deps.generate()
        if self.settings.os == "Linux":
            # breakpad.pc and breakpad-client.pc from the breakpad package's components.
            PkgConfigDeps(self).generate()

    def build(self):
        cmake = CMake(self)
        cmake.configure()
        cmake.build()

    def package(self):
        copy(self, "LICENSE.LGPL2.1", self.source_folder, os.path.join(self.package_folder, "licenses"))
        if self.settings.os != "Linux":
            # Bundled only where the package builds Breakpad itself.
            copy(self, "LICENSE", os.path.join(self.source_folder, "3rdparty", "breakpad", "google-breakpad"),
                 os.path.join(self.package_folder, "licenses", "breakpad"))
        if self.settings.os == "Macos":
            # The BSD-3-Clause stub that replaces Breakpad's breakpad_nlist_64.cc: its notice is the
            # header comment of the file.
            stub = load(self, os.path.join(self.source_folder, "3rdparty", "breakpad", "breakpad_nlist_stub.cc"))
            save(self, os.path.join(self.package_folder, "licenses", "breakpad_nlist_stub"),
                 stub[:stub.index("*/") + 2] + "\n")
        cmake = CMake(self)
        cmake.install()
        rmdir(self, os.path.join(self.package_folder, "lib", "cmake"))

    def package_info(self):
        self.cpp_info.set_property("cmake_file_name", "CrashReporterQt")

        if self.settings.os == "Linux":
            breakpad = ["breakpad::client"]
        else:
            breakpad = ["crashreporter-breakpad"]
            bundled = self.cpp_info.components["crashreporter-breakpad"]
            bundled.libs = ["crashreporter-breakpad"]
            bundled.includedirs = []
            if is_apple_os(self):
                bundled.system_libs = ["pthread"]
                # MachIPC.mm and the mach-o readers.
                bundled.frameworks = ["Foundation"]

        handler = self.cpp_info.components["handler"]
        handler.set_property("cmake_target_name", "CrashReporterQt::Handler")
        handler.libs = ["crashreporter-handler"]
        handler.includedirs = [os.path.join("include", "CrashReporterQt")]
        handler.requires = ["qt::qtCore"] + breakpad

        gui = self.cpp_info.components["gui"]
        gui.set_property("cmake_target_name", "CrashReporterQt::Gui")
        gui.libs = ["crashreporter-gui"]
        gui.includedirs = [os.path.join("include", "CrashReporterQt")]
        # Upstream links it PRIVATE to breakpad too, but the dialog uses none of its symbols.
        gui.requires = ["qt::qtCore", "qt::qtWidgets", "qt::qtNetwork"]
