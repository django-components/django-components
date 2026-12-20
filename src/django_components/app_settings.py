# ruff: noqa: N802, PLC0415
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import Enum
from os import PathLike
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Any,
    Generic,
    Literal,
    NamedTuple,
    TypeAlias,
    TypeVar,
    cast,
)

from django.conf import settings

from django_components.util.misc import default

if TYPE_CHECKING:
    from django_components.extension import ComponentExtension
    from django_components.tag_formatter import TagFormatterABC


T = TypeVar("T")


ContextBehaviorType: TypeAlias = Literal["django", "isolated"]


class ContextBehavior(str, Enum):
    """
    Configure how (and whether) the context is passed to the component fills
    and what variables are available inside the [`{% fill %}`](./template_tags.md#fill) tags.

    Also see [Component context and scope](../concepts/advanced/component_context_scope.md#context-behavior).

    **Options:**

    - `django`: With this setting, component fills behave as usual Django tags.
    - `isolated`: This setting makes the component fills behave similar to Vue or React.
    """

    DJANGO = "django"
    """
    With this setting, component fills behave as usual Django tags.
    That is, they enrich the context, and pass it along.

    1. Component fills use the context of the component they are within.
    2. Variables from [`Component.get_template_data()`][Component.get_template_data]
    are available to the component fill.

    Examples:
        Given this template
        ```django
        {% with cheese="feta" %}
          {% component 'my_comp' %}
            {{ my_var }}  # my_var
            {{ cheese }}  # cheese
          {% endcomponent %}
        {% endwith %}
        ```

        and this context returned from the `Component.get_template_data()` method
        ```python
        { "my_var": 123 }
        ```

        Then if component "my_comp" defines context
        ```python
        { "my_var": 456 }
        ```

        Then this will render:
        ```django
        456   # my_var
        feta  # cheese
        ```

        Because "my_comp" overrides the variable "my_var",
        so `{{ my_var }}` equals `456`.

        And variable "cheese" will equal `feta`, because the fill CAN access
        the current context.
    """

    ISOLATED = "isolated"
    """
    This setting makes the component fills behave similar to Vue or React, where
    the fills use EXCLUSIVELY the context variables defined in
    [`Component.get_template_data()`][Component.get_template_data].

    Examples:
        Given this template
        ```django
        {% with cheese="feta" %}
          {% component 'my_comp' %}
            {{ my_var }}  # my_var
            {{ cheese }}  # cheese
          {% endcomponent %}
        {% endwith %}
        ```

        and this context returned from the `get_template_data()` method
        ```python
        { "my_var": 123 }
        ```

        Then if component "my_comp" defines context
        ```python
        { "my_var": 456 }
        ```

        Then this will render:
        ```django
        123   # my_var
              # cheese
        ```

        Because both variables "my_var" and "cheese" are taken from the root context.
        Since "cheese" is not defined in root context, it's empty.
    """


ReloadModeType: TypeAlias = Literal["off", "hot", "restart"]

CacheResourcePolicyType: TypeAlias = Literal["same-origin", "same-site", "cross-origin"]
_CACHE_RESOURCE_POLICY_VALUES = ("same-origin", "same-site", "cross-origin")


class ReloadMode(str, Enum):
    """
    Configure how django_components reacts when component files
    (HTML templates, JS, CSS) change on disk while the dev server is running.

    Also see [Hot-reloading component files during development](
    ../guides/setup/development_server.md#hot-reloading-component-files-during-development).

    **Options:**

    - `off`: No file watching. Changes are not picked up until the server is manually restarted.
    - `hot`: Clear the in-memory component cache so the next render reads fresh content from disk.
      The dev server keeps running - no restart.
    - `restart`: Same as `hot`, but also restarts the dev server. Deprecated, will be removed in 2.0.
    """

    OFF = "off"
    """No file watching. Component file changes are not picked up until the server is manually restarted."""

    HOT = "hot"
    """
    Clear the in-memory component cache when a component file changes, so the next
    render reads fresh content from disk. The dev server keeps running without a restart.
    """

    # TODO_REMOVE_IN_V2
    RESTART = "restart"
    """
    Same cache-clearing behavior as `hot`, but also triggers a full dev server restart.

    Deprecated. Use `hot` instead. Will be removed in 2.0.
    """


# This is the source of truth for the settings that are available. If the documentation
# or the defaults do NOT match this, they should be updated.
class ComponentsSettings(NamedTuple):
    """
    Settings available for django_components.

    Examples:
        ```python
        COMPONENTS = ComponentsSettings(
            autodiscover=False,
            dirs = [BASE_DIR / "components"],
        )
        ```

    """

    extensions: Sequence[type["ComponentExtension"] | str] | None = None
    """
    List of [extensions](../concepts/advanced/extensions.md) to be loaded.

    The extensions can be specified as:

    - Python import path, e.g. `"path.to.my_extension.MyExtension"`.
    - Extension class, e.g. `my_extension.MyExtension`.

    Read more about [extensions](../concepts/advanced/extensions.md).

    Examples:
        ```python
        COMPONENTS = ComponentsSettings(
            extensions=[
                "path.to.my_extension.MyExtension",
                StorybookExtension,
            ],
        )
        ```
    """

    extensions_defaults: dict[str, Any] | None = None
    """
    Global defaults for the extension classes.

    Read more about [Extension defaults](../concepts/advanced/extensions.md#extension-defaults).

    Examples:
        ```python
        COMPONENTS = ComponentsSettings(
            extensions_defaults={
                "my_extension": {
                    "my_setting": "my_value",
                },
                "cache": {
                    "enabled": True,
                    "ttl": 60,
                },
            },
        )
        ```
    """

    autodiscover: bool | None = None
    """
    Toggle whether to run [autodiscovery](../concepts/fundamentals/autodiscovery.md) at the Django server startup.

    Defaults to `True`

    ```python
    COMPONENTS = ComponentsSettings(
        autodiscover=False,
    )
    ```
    """

    dirs: Sequence[str | PathLike | tuple[str, str] | tuple[str, PathLike]] | None = None
    """
    Specify the directories that contain your components.

    Defaults to `[Path(settings.BASE_DIR) / "components"]`. That is, the root `components/` app.

    Directories must be full paths, same as with
    [STATICFILES_DIRS](https://docs.djangoproject.com/en/5.2/ref/settings/#std-setting-STATICFILES_DIRS).

    These locations are searched during [autodiscovery](../concepts/fundamentals/autodiscovery.md),
    or when you [define HTML, JS, or CSS as separate files](../concepts/fundamentals/html_js_css_files.md).

    ```python
    COMPONENTS = ComponentsSettings(
        dirs=[BASE_DIR / "components"],
    )
    ```

    Set to empty list to disable global components directories:

    ```python
    COMPONENTS = ComponentsSettings(
        dirs=[],
    )
    ```
    """

    app_dirs: Sequence[str] | None = None
    """
    Specify the app-level directories that contain your components.

    Defaults to `["components"]`. That is, for each Django app, we search `<app>/components/` for components.

    The paths must be relative to app, e.g.:

    ```python
    COMPONENTS = ComponentsSettings(
        app_dirs=["my_comps"],
    )
    ```

    To search for `<app>/my_comps/`.

    These locations are searched during [autodiscovery](../concepts/fundamentals/autodiscovery.md),
    or when you [define HTML, JS, or CSS as separate files](../concepts/fundamentals/html_js_css_files.md).

    Set to empty list to disable app-level components:

    ```python
    COMPONENTS = ComponentsSettings(
        app_dirs=[],
    )
    ```
    """

    cache: str | None = None
    """
    Name of the [Django cache](https://docs.djangoproject.com/en/5.2/topics/cache/)
    to be used for storing component's JS and CSS files.

    If `None`, a [`LocMemCache`](https://docs.djangoproject.com/en/5.2/topics/cache/#local-memory-caching)
    stores each component's JS and CSS, and a separate in-memory store holds the JS and CSS variables
    from [`get_js_data()`][Component.get_js_data] and [`get_css_data()`][Component.get_css_data].
    [`vars_cache_max_age`][ComponentsSettings.vars_cache_max_age] and
    [`vars_cache_max_bytes`][ComponentsSettings.vars_cache_max_bytes] limit that second store.

    If set, everything goes in the named cache, and that cache's own `TIMEOUT` and limits apply.
    Variables can hold data from your users, so set a `TIMEOUT` or a size limit on that cache.
    With `"TIMEOUT": None` and no limit, each new value that `get_js_data()` or `get_css_data()`
    returns adds an entry that stays for good.

    Defaults to `None`.

    Read more about [caching](../guides/setup/caching.md).

    ```python
    COMPONENTS = ComponentsSettings(
        cache="my_cache",
    )
    ```
    """

    context_behavior: ContextBehaviorType | None = None
    """
    Configure whether, inside a component template, you can use variables from the outside
    ([`"django"`][ContextBehavior.DJANGO])
    or not ([`"isolated"`][ContextBehavior.ISOLATED]).
    This also affects what variables are available inside the [`{% fill %}`](./template_tags.md#fill)
    tags.

    Also see [Component context and scope](../concepts/advanced/component_context_scope.md#context-behavior).

    Defaults to `"django"`.

    ```python
    COMPONENTS = ComponentsSettings(
        context_behavior="isolated",
    )
    ```

    > NOTE: `context_behavior` and `slot_context_behavior` options were merged in v0.70.
    >
    > If you are migrating from BEFORE v0.67, set `context_behavior` to `"django"`.
    > From v0.67 to v0.78 (incl) the default value was `"isolated"`.
    >
    > For v0.79 and later, the default is again `"django"`. See
    > [the rationale for this change](https://github.com/django-components/django-components/issues/498).
    """

    # TODO_V2 - remove. Users should use extension defaults instead.
    debug_highlight_components: bool | None = None
    """
    DEPRECATED. Use
    [`extensions_defaults`][ComponentsSettings.extensions_defaults]
    instead. Will be removed in 2.0.

    Enable / disable component highlighting.
    See [Troubleshooting](../guides/other/troubleshooting.md#component-and-slot-highlighting) for more details.

    Defaults to `False`.

    ```python
    COMPONENTS = ComponentsSettings(
        debug_highlight_components=True,
    )
    ```
    """

    # TODO_V2 - remove. Users should use extension defaults instead.
    debug_highlight_slots: bool | None = None
    """
    DEPRECATED. Use
    [`extensions_defaults`][ComponentsSettings.extensions_defaults]
    instead. Will be removed in 2.0.

    Enable / disable slot highlighting.
    See [Troubleshooting](../guides/other/troubleshooting.md#component-and-slot-highlighting) for more details.

    Defaults to `False`.

    ```python
    COMPONENTS = ComponentsSettings(
        debug_highlight_slots=True,
    )
    ```
    """

    dynamic_component_name: str | None = None
    """
    By default, the [dynamic component][DynamicComponent]
    is registered under the name `"dynamic"`.

    In case of a conflict, you can use this setting to change the component name used for
    the dynamic components.

    ```python
    # settings.py
    COMPONENTS = ComponentsSettings(
        dynamic_component_name="my_dynamic",
    )
    ```

    After which you will be able to use the dynamic component with the new name:

    ```django
    {% component "my_dynamic" is=table_comp data=table_data headers=table_headers %}
        {% fill "pagination" %}
            {% component "pagination" / %}
        {% endfill %}
    {% endcomponent %}
    ```
    """

    libraries: list[str] | None = None
    """
    Configure extra python modules that should be loaded.

    This may be useful if you are not using the [autodiscovery feature](../concepts/fundamentals/autodiscovery.md),
    or you need to load components from non-standard locations. Thus you can have
    a structure of components that is independent from your apps.

    Expects a list of python module paths. Defaults to empty list.

    Examples:
        ```python
        COMPONENTS = ComponentsSettings(
            libraries=[
                "mysite.components.forms",
                "mysite.components.buttons",
                "mysite.components.cards",
            ],
        )
        ```

        This would be the equivalent of importing these modules from within Django's
        [`AppConfig.ready()`](https://docs.djangoproject.com/en/5.2/ref/applications/#django.apps.AppConfig.ready):

        ```python
        class MyAppConfig(AppConfig):
            def ready(self):
                import "mysite.components.forms"
                import "mysite.components.buttons"
                import "mysite.components.cards"
        ```

    # Manually loading libraries

    In the rare case that you need to manually trigger the import of libraries, you can use
    the [`import_libraries()`][import_libraries] function:

    ```python
    from django_components import import_libraries

    import_libraries()
    ```
    """

    multiline_tags: bool | None = None
    """
    Enable / disable
    [multiline support for template tags](../concepts/fundamentals/template_tag_syntax.md#multiline-tags).
    If `True`, template tags like `{% component %}` or `{{ my_var }}` can span multiple lines.

    Defaults to `True`.

    Disable this setting if you are making custom modifications to Django's
    regular expression for parsing templates at `django.template.base.tag_re`.

    ```python
    COMPONENTS = ComponentsSettings(
        multiline_tags=False,
    )
    ```
    """

    # TODO_REMOVE_IN_V2
    reload_on_template_change: bool | None = None
    """Deprecated. Use
    [`COMPONENTS.reload_on_file_change`][ComponentsSettings.reload_on_file_change]
    instead."""

    reload_on_file_change: bool | ReloadModeType | None = None
    """
    Configure how django_components reacts when component files
    (HTML templates, JS, CSS) change on disk while the dev server is running.

    See [Hot-reloading component files during development](
    ../guides/setup/development_server.md#hot-reloading-component-files-during-development).

    **Options:**

    - `False` or `"off"` - No file watching. Changes are not picked up until the server
      is manually restarted.
    - `True` or `"hot"` - Clear the in-memory component cache so the next render reads fresh
      content from disk. The dev server keeps running without a restart.
    - `"restart"` - Same as `"hot"`, but also triggers a full dev server restart.
      Deprecated, will be removed in 2.0.

    Defaults to `"hot"`.

    !!! warning

        This setting should be used only in the dev environment!
    """

    static_files_allowed: list[str | re.Pattern] | None = None
    """
    A list of file extensions (including the leading dot) that define which files within
    [`COMPONENTS.dirs`][ComponentsSettings.dirs]
    or
    [`COMPONENTS.app_dirs`][ComponentsSettings.app_dirs]
    are treated as [static files](https://docs.djangoproject.com/en/5.2/howto/static-files/).

    If a file is matched against any of the patterns, it's considered a static file. Such files are collected
    when running [`collectstatic`](https://docs.djangoproject.com/en/5.2/ref/contrib/staticfiles/#collectstatic),
    and can be accessed under the
    [static file endpoint](https://docs.djangoproject.com/en/5.2/ref/settings/#static-url).

    You can also pass in compiled regexes ([`re.Pattern`](https://docs.python.org/3/library/re.html#re.Pattern))
    for more advanced patterns.

    By default, JS, CSS, and common image and font file formats are considered static files:

    ```python
    COMPONENTS = ComponentsSettings(
        static_files_allowed=[
            ".css",
            ".js", ".jsx", ".ts", ".tsx",
            # Images
            ".apng", ".png", ".avif", ".gif", ".jpg",
            ".jpeg",  ".jfif", ".pjpeg", ".pjp", ".svg",
            ".webp", ".bmp", ".ico", ".cur", ".tif", ".tiff",
            # Fonts
            ".eot", ".ttf", ".woff", ".otf", ".svg",
        ],
    )
    ```

    !!! warning

        Exposing your Python files can be a security vulnerability.
        See [Security notes](../overview/security_notes.md).
    """

    # TODO_REMOVE_IN_V2
    forbidden_static_files: list[str | re.Pattern] | None = None
    """Deprecated. Use
    [`COMPONENTS.static_files_forbidden`][ComponentsSettings.static_files_forbidden]
    instead."""

    static_files_forbidden: list[str | re.Pattern] | None = None
    """
    A list of file extensions (including the leading dot) that define which files within
    [`COMPONENTS.dirs`][ComponentsSettings.dirs]
    or
    [`COMPONENTS.app_dirs`][ComponentsSettings.app_dirs]
    will NEVER be treated as [static files](https://docs.djangoproject.com/en/5.2/howto/static-files/).

    If a file is matched against any of the patterns, it will never be considered a static file,
    even if the file matches a pattern in
    [`static_files_allowed`][ComponentsSettings.static_files_allowed].

    Use this setting together with
    [`static_files_allowed`][ComponentsSettings.static_files_allowed]
    for a fine control over what file types will be exposed.

    You can also pass in compiled regexes ([`re.Pattern`](https://docs.python.org/3/library/re.html#re.Pattern))
    for more advanced patterns.

    By default, any HTML and Python are considered NOT static files:

    ```python
    COMPONENTS = ComponentsSettings(
        static_files_forbidden=[
            ".html", ".django", ".dj", ".tpl",
            # Python files
            ".py", ".pyc",
        ],
    )
    ```

    !!! warning

        Exposing your Python files can be a security vulnerability.
        See [Security notes](../overview/security_notes.md).
    """

    tag_formatter: "TagFormatterABC | str | None" = None
    """
    Configure what syntax is used inside Django templates to render components.
    See the [available tag formatters](./tag_formatters.md).

    Defaults to `"django_components.component_formatter"`.

    Learn more about [Customizing component tags with TagFormatter](../concepts/advanced/tag_formatters.md).

    Can be set either as direct reference:

    ```python
    from django_components import component_formatter

    COMPONENTS = ComponentsSettings(
        "tag_formatter": component_formatter
    )
    ```

    Or as an import string;

    ```python
    COMPONENTS = ComponentsSettings(
        "tag_formatter": "django_components.component_formatter"
    )
    ```

    Examples:
        - `"django_components.component_formatter"`

            Set

            ```python
            COMPONENTS = ComponentsSettings(
                "tag_formatter": "django_components.component_formatter"
            )
            ```

            To write components like this:

            ```django
            {% component "button" href="..." %}
                Click me!
            {% endcomponent %}
            ```

        - `django_components.component_shorthand_formatter`

            Set

            ```python
            COMPONENTS = ComponentsSettings(
                "tag_formatter": "django_components.component_shorthand_formatter"
            )
            ```

            To write components like this:

            ```django
            {% button href="..." %}
                Click me!
            {% endbutton %}
            ```
    """

    # TODO_V2 - remove
    template_cache_size: int | None = None
    """
    DEPRECATED. Template caching will be removed in 2.0.

    Configure the maximum amount of Django templates to be cached.

    Defaults to `128`.

    Each time a [Django template](https://docs.djangoproject.com/en/5.2/ref/templates/api/#django.template.Template)
    is rendered, it is cached to a global in-memory cache (using Python's
    [`lru_cache`](https://docs.python.org/3/library/functools.html#functools.lru_cache)
    decorator). This speeds up the next render of the component.
    As the same component is often used many times on the same page, these savings add up.

    By default the cache holds 128 component templates in memory, which should be enough for most sites.
    But if you have a lot of components, or if you are overriding
    [`Component.get_template()`][Component.get_template]
    to render many dynamic templates, you can increase this number.

    ```python
    COMPONENTS = ComponentsSettings(
        template_cache_size=256,
    )
    ```

    To remove the cache limit altogether and cache everything, set `template_cache_size` to `None`.

    ```python
    COMPONENTS = ComponentsSettings(
        template_cache_size=None,
    )
    ```

    If you want to add templates to the cache yourself, you can use
    [`cached_template()`][cached_template]:

    ```python
    from django_components import cached_template

    cached_template("Variable: {{ variable }}")

    # You can optionally specify Template class, and other Template inputs:
    class MyTemplate(Template):
        pass

    cached_template(
        "Variable: {{ variable }}",
        template_cls=MyTemplate,
        name=...
        origin=...
        engine=...
    )
    ```
    """

    vars_cache_max_age: int | None = None
    """
    How many seconds to keep the JS and CSS variables from
    [`get_js_data()`][Component.get_js_data] and [`get_css_data()`][Component.get_css_data]
    after they were last used.

    Defaults to `86400` (24 hours).

    This applies only to the default in-memory store. When you set
    [`COMPONENTS.cache`][ComponentsSettings.cache], that cache's own `TIMEOUT` applies instead.

    Rendering a component counts as using its variables, and so does replaying its HTML from
    [`{% cache %}`](../concepts/advanced/component_caching.md) or
    [`Component.Cache`][Component.Cache]. A whole page that you keep in a cache of your own
    does not count. HTML rendered with the `"fragment"` strategy fetches the variables when
    it loads, so keep this longer than you keep such HTML.

    When a render finds that the variables are gone, the component's `$onComponent` callbacks
    do not run, or its CSS variables are unset, and a warning is logged.

    Must be `None`, which uses the default, or a positive integer of at most `sys.maxsize`.
    Any other value raises a `ValueError` when Django starts. There is no way to turn
    the limit off, but you can set a very large number.

    ```python
    COMPONENTS = ComponentsSettings(
        vars_cache_max_age=7 * 24 * 60 * 60,
    )
    ```
    """

    vars_cache_max_bytes: int | None = None
    """
    How much memory each server process may use to keep the JS and CSS variables from
    [`get_js_data()`][Component.get_js_data] and [`get_css_data()`][Component.get_css_data].

    Defaults to `67108864` (64 MiB).

    This applies only to the default in-memory store. When you set
    [`COMPONENTS.cache`][ComponentsSettings.cache], that cache's own limits apply instead.

    This is an estimate of the memory used, and it is close to the real figure.

    Each distinct set of variables is stored once. When the store is full, it drops the variables
    that were used longest ago, and they are missing as described in
    [`COMPONENTS.vars_cache_max_age`][ComponentsSettings.vars_cache_max_age], until a render
    produces the same variables again. So if your components produce many distinct values,
    raise this limit.

    Variables larger than the whole limit are not stored, and a warning is logged.

    Must be `None`, which uses the default, or a positive integer of at most `sys.maxsize`.
    Any other value raises a `ValueError` when Django starts. There is no way to turn
    the limit off, but you can set a very large number.

    ```python
    COMPONENTS = ComponentsSettings(
        vars_cache_max_bytes=256 * 1024 * 1024,
    )
    ```
    """

    cache_resource_policy: CacheResourcePolicyType | None = None
    """
    Value of the `Cross-Origin-Resource-Policy` header on the answers from the `/components/cache/` route
    for a well-formed URL, its 404s included. See
    [MDN](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Resource-Policy).

    - `"same-origin"` - Only pages on the same origin can load the component JS and CSS files.
      Other sites can neither load them with `<script>` or `<link>` tags nor tell an existing URL
      from a missing one.
    - `"same-site"` - Pages on the same site (e.g. other subdomains) can load them too.
    - `"cross-origin"` - Any page can load them. Use this with a cross-origin isolated page
      (`Cross-Origin-Embedder-Policy: require-corp`) on another origin.
    - `None` - No header is sent.

    Defaults to `None`.

    Do not use `"same-origin"` if pages on another origin load these files, for example when a page
    on one domain embeds fragments rendered by your app on another domain, or when the route is
    served from a CDN on a different origin.

    Read more about
    [why these files are public](../concepts/fundamentals/html_js_css_variables.md#js-and-css-variables-are-public).

    ```python
    COMPONENTS = ComponentsSettings(
        cache_resource_policy="same-origin",
    )
    ```
    """


# NOTE: Some defaults depend on the Django settings, which may not yet be
# initialized at the time that these settings are generated. For such cases
# we define the defaults as a factory function, and use the `Dynamic` class to
# mark such fields.
@dataclass(frozen=True)
class Dynamic(Generic[T]):
    getter: Callable[[], T]


# This is the source of truth for the settings defaults. If the documentation
# does NOT match it, the documentation should be updated.
#
# NOTE: Because we need to access Django settings to generate default dirs
#       for `COMPONENTS.dirs`, we do it lazily.
# NOTE 2: We show the defaults in the documentation, together with the comments
#        (except for the `Dynamic` instances and comments like `type: ignore`).
#        So `fmt: off` turns off Black/Ruff formatting and `snippet:defaults` allows
#        us to extract the snippet from the file.
#
# fmt: off
# --snippet:defaults--
defaults = ComponentsSettings(
    autodiscover=True,
    cache=None,
    cache_resource_policy=None,  # None | "same-origin" | "same-site" | "cross-origin"
    context_behavior=ContextBehavior.DJANGO.value,  # "django" | "isolated"
    # Root-level "components" dirs, e.g. `/path/to/proj/components/`
    dirs=Dynamic(lambda: [Path(settings.BASE_DIR) / "components"]),  # type: ignore[arg-type]
    # App-level "components" dirs, e.g. `[app]/components/`
    app_dirs=["components"],
    debug_highlight_components=False,
    debug_highlight_slots=False,
    dynamic_component_name="dynamic",
    extensions=[],
    extensions_defaults={},
    libraries=[],  # E.g. ["mysite.components.forms", ...]
    multiline_tags=True,
    reload_on_file_change="hot",
    static_files_allowed=[
        ".css",
        ".js", ".jsx", ".ts", ".tsx",
        # Images
        ".apng", ".png", ".avif", ".gif", ".jpg",
        ".jpeg", ".jfif", ".pjpeg", ".pjp", ".svg",
        ".webp", ".bmp", ".ico", ".cur", ".tif", ".tiff",
        # Fonts
        ".eot", ".ttf", ".woff", ".otf", ".svg",
    ],
    static_files_forbidden=[
        # See https://marketplace.visualstudio.com/items?itemName=junstyle.vscode-django-support
        ".html", ".django", ".dj", ".tpl",
        # Python files
        ".py", ".pyc",
    ],
    tag_formatter="django_components.component_formatter",
    template_cache_size=128,
    vars_cache_max_age=24 * 60 * 60,
    vars_cache_max_bytes=64 * 1024 * 1024,
)
# --endsnippet:defaults--
# fmt: on


# Interface through which we access the settings.
#
# This is the only place where we actually access the settings.
# The settings are merged with defaults, and then validated.
#
# The settings are then available through the `app_settings` object.
#
# Settings are loaded from Django settings only once, at `apps.py` in `ready()`.
class InternalSettings:
    def __init__(self) -> None:
        self._settings: ComponentsSettings | None = None

    def _load_settings(self) -> None:
        data = getattr(settings, "COMPONENTS", {})
        components_settings = ComponentsSettings(**data) if not isinstance(data, ComponentsSettings) else data

        # Merge we defaults and otherwise initialize if necessary

        # For DIRS setting, we use a getter for the default value, because the default value
        # uses Django settings, which may not yet be initialized at the time these settings are generated.
        dirs_default_fn = cast("Dynamic[Sequence[str | tuple[str, str]]]", defaults.dirs)
        dirs_default = dirs_default_fn.getter()

        self._settings = ComponentsSettings(
            autodiscover=default(components_settings.autodiscover, defaults.autodiscover),
            cache=default(components_settings.cache, defaults.cache),
            cache_resource_policy=self._prepare_cache_resource_policy(components_settings),
            dirs=default(components_settings.dirs, dirs_default),
            app_dirs=default(components_settings.app_dirs, defaults.app_dirs),
            debug_highlight_components=default(
                components_settings.debug_highlight_components,
                defaults.debug_highlight_components,
            ),
            debug_highlight_slots=default(components_settings.debug_highlight_slots, defaults.debug_highlight_slots),
            dynamic_component_name=default(
                components_settings.dynamic_component_name,
                defaults.dynamic_component_name,
            ),
            libraries=default(components_settings.libraries, defaults.libraries),
            extensions=self._prepare_extensions(components_settings),
            extensions_defaults=default(components_settings.extensions_defaults, defaults.extensions_defaults),
            multiline_tags=default(components_settings.multiline_tags, defaults.multiline_tags),
            reload_on_file_change=self._prepare_reload_on_file_change(components_settings),
            template_cache_size=default(components_settings.template_cache_size, defaults.template_cache_size),
            static_files_allowed=default(components_settings.static_files_allowed, defaults.static_files_allowed),
            static_files_forbidden=self._prepare_static_files_forbidden(components_settings),
            context_behavior=self._prepare_context_behavior(components_settings),
            tag_formatter=default(components_settings.tag_formatter, defaults.tag_formatter),  # type: ignore[arg-type]
            vars_cache_max_age=self._prepare_positive_int(
                "vars_cache_max_age",
                default(components_settings.vars_cache_max_age, defaults.vars_cache_max_age),
            ),
            vars_cache_max_bytes=self._prepare_positive_int(
                "vars_cache_max_bytes",
                default(components_settings.vars_cache_max_bytes, defaults.vars_cache_max_bytes),
            ),
        )

    def _get_settings(self) -> ComponentsSettings:
        if self._settings is None:
            self._load_settings()
        return cast("ComponentsSettings", self._settings)

    def _prepare_extensions(self, new_settings: ComponentsSettings) -> "Sequence[type[ComponentExtension]]":
        # User-provided extensions
        extensions: Sequence[type[ComponentExtension] | str] = default(
            new_settings.extensions,
            cast("list[str]", defaults.extensions),
        )

        # Prepend built-in extensions (these are always loaded)
        from django_components.extensions.autodiscovery import AutodiscoveryExtension
        from django_components.extensions.cache import CacheExtension
        from django_components.extensions.debug_highlight import DebugHighlightExtension
        from django_components.extensions.defaults import DefaultsExtension
        from django_components.extensions.dependencies import DependenciesExtension
        from django_components.extensions.view import ViewExtension

        built_in_extensions = [
            AutodiscoveryExtension,
            CacheExtension,
            DefaultsExtension,
            DependenciesExtension,
            ViewExtension,
            DebugHighlightExtension,
        ]

        # Combine built-in extensions with user extensions
        all_extensions = [*built_in_extensions, *extensions]
        return all_extensions  # type: ignore[return-value]

    def _prepare_reload_on_file_change(self, new_settings: ComponentsSettings) -> ReloadModeType:
        val = new_settings.reload_on_file_change
        # TODO_REMOVE_IN_V2
        if val is None:
            val = new_settings.reload_on_template_change

        resolved = default(val, defaults.reload_on_file_change)

        # TODO_REMOVE_IN_V2 - Normalize bool to ReloadMode string
        if resolved is True:
            return "hot"
        if resolved is False:
            return "off"

        if resolved not in ("off", "hot", "restart"):
            raise ValueError(
                f"Invalid value for 'reload_on_file_change': {resolved!r}."
                " Must be one of: False, True, 'off', 'hot', 'restart'."
            )

        return cast("ReloadModeType", resolved)

    def _prepare_static_files_forbidden(self, new_settings: ComponentsSettings) -> list[str | re.Pattern]:
        val = new_settings.static_files_forbidden
        # TODO_REMOVE_IN_V2
        if val is None:
            val = new_settings.forbidden_static_files

        return default(val, cast("list[str | re.Pattern]", defaults.static_files_forbidden))

    def _prepare_cache_resource_policy(self, new_settings: ComponentsSettings) -> CacheResourcePolicyType | None:
        value = default(new_settings.cache_resource_policy, defaults.cache_resource_policy)
        if value is not None and value not in _CACHE_RESOURCE_POLICY_VALUES:
            raise ValueError(
                f"COMPONENTS.cache_resource_policy must be None or one of {list(_CACHE_RESOURCE_POLICY_VALUES)},"
                f" got {value!r}"
            )
        return cast("CacheResourcePolicyType | None", value)

    def _prepare_positive_int(self, name: str, value: Any) -> int:
        # `type()` rather than `isinstance()`, because `True` is an `int` and would pass as 1.
        # The upper bound keeps a value from failing later, on each render, when added to the clock.
        if type(value) is not int or not 0 < value <= sys.maxsize:
            raise ValueError(f"COMPONENTS.{name} must be a positive integer of at most {sys.maxsize}, got {value!r}")
        return value

    def _prepare_context_behavior(self, new_settings: ComponentsSettings) -> Literal["django", "isolated"]:
        raw_value = cast(
            "Literal['django', 'isolated']",
            default(new_settings.context_behavior, defaults.context_behavior),
        )
        try:
            ContextBehavior(raw_value)
        except ValueError as err:
            valid_values = [behavior.value for behavior in ContextBehavior]
            raise ValueError(f"Invalid context behavior: {raw_value}. Valid options are {valid_values}") from err

        return raw_value

    @property
    def AUTODISCOVER(self) -> bool:
        return self._get_settings().autodiscover  # type: ignore[return-value]

    @property
    def CACHE(self) -> str | None:
        return self._get_settings().cache

    @property
    def CACHE_RESOURCE_POLICY(self) -> CacheResourcePolicyType | None:
        return self._get_settings().cache_resource_policy

    @property
    def DIRS(self) -> Sequence[str | PathLike | tuple[str, str] | tuple[str, PathLike]]:
        return self._get_settings().dirs  # type: ignore[return-value]

    @property
    def APP_DIRS(self) -> Sequence[str]:
        return self._get_settings().app_dirs  # type: ignore[return-value]

    @property
    def DEBUG_HIGHLIGHT_COMPONENTS(self) -> bool:
        return self._get_settings().debug_highlight_components  # type: ignore[return-value]

    @property
    def DEBUG_HIGHLIGHT_SLOTS(self) -> bool:
        return self._get_settings().debug_highlight_slots  # type: ignore[return-value]

    @property
    def DYNAMIC_COMPONENT_NAME(self) -> str:
        return self._get_settings().dynamic_component_name  # type: ignore[return-value]

    @property
    def LIBRARIES(self) -> list[str]:
        return self._get_settings().libraries  # type: ignore[return-value]

    @property
    def EXTENSIONS(self) -> Sequence[type["ComponentExtension"] | str]:
        return self._get_settings().extensions  # type: ignore[return-value]

    @property
    def EXTENSIONS_DEFAULTS(self) -> dict[str, Any]:
        return self._get_settings().extensions_defaults  # type: ignore[return-value]

    @property
    def MULTILINE_TAGS(self) -> bool:
        return self._get_settings().multiline_tags  # type: ignore[return-value]

    @property
    def RELOAD_ON_FILE_CHANGE(self) -> ReloadModeType:
        return self._get_settings().reload_on_file_change  # type: ignore[return-value]

    @property
    def TEMPLATE_CACHE_SIZE(self) -> int:
        return self._get_settings().template_cache_size  # type: ignore[return-value]

    @property
    def VARS_CACHE_MAX_AGE(self) -> int:
        return self._get_settings().vars_cache_max_age  # type: ignore[return-value]

    @property
    def VARS_CACHE_MAX_BYTES(self) -> int:
        return self._get_settings().vars_cache_max_bytes  # type: ignore[return-value]

    @property
    def STATIC_FILES_ALLOWED(self) -> Sequence[str | re.Pattern]:
        return self._get_settings().static_files_allowed  # type: ignore[return-value]

    @property
    def STATIC_FILES_FORBIDDEN(self) -> Sequence[str | re.Pattern]:
        return self._get_settings().static_files_forbidden  # type: ignore[return-value]

    @property
    def CONTEXT_BEHAVIOR(self) -> ContextBehavior:
        return ContextBehavior(self._get_settings().context_behavior)

    @property
    def TAG_FORMATTER(self) -> "TagFormatterABC | str":
        return self._get_settings().tag_formatter  # type: ignore[return-value]


app_settings = InternalSettings()
