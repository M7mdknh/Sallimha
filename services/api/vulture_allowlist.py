"""Names Vulture reports that are used by frameworks, not by this code (read by `make deadcode` via [tool.vulture]).

Each entry says who uses it. Add a name here only with that reason; never to silence a real dead-code finding."""

auto_schema  # noqa: B018, F821  # drf-spectacular calls OpenApiAuthenticationExtension.get_security_definition(auto_schema)
