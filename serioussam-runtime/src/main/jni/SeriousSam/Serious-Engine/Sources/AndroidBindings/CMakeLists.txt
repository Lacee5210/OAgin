set(
  SOURCES

  bindings.cpp
)

add_library(SeriousSamNatives SHARED ${SOURCES})
set_target_properties(SeriousSamNatives PROPERTIES OUTPUT_NAME "SeriousSamOagin")
target_link_libraries(SeriousSamNatives android EGL GLESv2 log OpenSLES)

# attach serious engine
target_link_libraries(SeriousSamNatives Engine)
target_link_libraries(SeriousSamNatives SeriousSam)

if (STATIC_LINKING)
  target_link_libraries(SeriousSamNatives EntitiesMP GameMP)
endif()
