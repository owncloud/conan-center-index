cmake_minimum_required(VERSION 3.15)
project(PackageTest CXX)

find_package(CrashReporterQt REQUIRED)

add_executable(example src/example.cpp src/gui.cpp)
target_compile_features(example PRIVATE cxx_std_17)
# The client links both: Handler into its sync library, Gui into the crash reporter executable.
target_link_libraries(example CrashReporterQt::Handler CrashReporterQt::Gui)
