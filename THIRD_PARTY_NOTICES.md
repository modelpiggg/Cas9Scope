# Cas9Scope 第三方版权与许可声明

本文件随发布候选包提供。Cas9Scope 原创代码、原创技术文档和项目原创截图按仓库根目录 `LICENSE` 中的 MIT License 授权；该授权不延伸至本文件列出的第三方软件、第三方数据或其他材料。各包应按下表所列其自身许可使用。许可证原文（以及发行包内存在的 NOTICE）放在 `THIRD_PARTY_LICENSES/`，文件按发行包的上游文本原样复制并以 SHA-256 命名/索引。

## Python 依赖（候选隔离环境安装树）

运行时 requirements 与测试环境中的发行包均列出；传递包由本轮环境安装树枚举。`License` 字段结合发行包实际许可证文本；没有声明/文本的项目不会仅凭 metadata 当作已确认。完整版本、原文相对路径与证据摘要见内部审计 CSV。

| Package | Version | License / SPDX | Role | 上游项目 / 来源 | 上游许可证文本 | 状态 |
|---|---:|---|---|---|---|---|
| `annotated-doc` | 0.0.7 | MIT (`MIT`) | Runtime | [上游项目/发行页](https://github.com/fastapi/annotated-doc) | `THIRD_PARTY_LICENSES/python/annotated-doc-0.0.7-fff170779a6a.txt` | Verified |
| `annotated-types` | 0.8.0 | MIT (`MIT`) | Runtime | [上游项目/发行页](https://github.com/annotated-types/annotated-types) | `THIRD_PARTY_LICENSES/python/annotated-types-0.8.0-fe1049884b1a.txt` | Verified |
| `anyio` | 4.16.0 | MIT (`MIT`) | Runtime | [上游项目/发行页](https://pypi.org/project/anyio/4.16.0/) | `THIRD_PARTY_LICENSES/python/anyio-4.16.0-5361ac9dc58f.txt` | Verified |
| `biopython` | 1.88 | Biopython License Agreement（Custom Permissive / Non-SPDX）；对文件头明确双许可的实际导入模块选择 BSD-3-Clause | Runtime | [Biopython 1.88 LICENSE.rst](https://github.com/biopython/biopython/blob/biopython-188/LICENSE.rst) | `THIRD_PARTY_LICENSES/python/biopython-1.88-18e727a6042b.rst` | Verified with Conditions |
| `certifi` | 2026.11.20 | MPL-2.0 (`MPL-2.0`) | Runtime | [上游项目/发行页](https://github.com/certifi/python-certifi) | `THIRD_PARTY_LICENSES/python/certifi-2026.11.20-e93716da6b9c.txt` | Verified |
| `click` | 8.5.1 | BSD-3-Clause (`BSD-3-Clause`) | Runtime | [上游项目/发行页](https://pypi.org/project/click/8.5.1/) | `THIRD_PARTY_LICENSES/python/click-8.5.1-9a8ad106a394.txt` | Verified |
| `colorama` | 0.4.6 | BSD-3-Clause (confirmed from distribution LICENSE text) (`BSD-3-Clause`) | Runtime + Test | [上游项目/发行页](https://github.com/tartley/colorama) | `THIRD_PARTY_LICENSES/python/colorama-0.4.6-cac35c02686e.txt` | Verified |
| `fastapi` | 0.135.1 | MIT (`MIT`) | Runtime | [上游项目/发行页](https://github.com/fastapi/fastapi) | `THIRD_PARTY_LICENSES/python/fastapi-0.135.1-4ec89ffc8148.txt` | Verified |
| `h11` | 0.16.0 | MIT (`MIT`) | Runtime | [上游项目/发行页](https://github.com/python-hyper/h11) | `THIRD_PARTY_LICENSES/python/h11-0.16.0-37db5bb85926.txt` | Verified |
| `httpcore` | 1.0.9 | BSD-3-Clause (`BSD-3-Clause`) | Runtime | [上游项目/发行页](https://www.encode.io/httpcore/) | `THIRD_PARTY_LICENSES/python/httpcore-1.0.9-fdcb59154c74.md` | Verified |
| `httptools` | 0.9.0 | MIT (`MIT`) | Runtime | [上游项目/发行页](https://github.com/MagicStack/httptools) | `THIRD_PARTY_LICENSES/python/httptools-0.9.0-1c028b059d7a.txt`, `THIRD_PARTY_LICENSES/python/httptools-0.9.0-5cd1b682c0cc.txt`, `THIRD_PARTY_LICENSES/python/httptools-0.9.0-279012e02a10.txt` | Verified |
| `httpx` | 0.28.1 | BSD-3-Clause (`BSD-3-Clause`) | Runtime | [上游项目/发行页](https://github.com/encode/httpx) | `THIRD_PARTY_LICENSES/python/httpx-0.28.1-4ec59d544f12.md` | Verified |
| `idna` | 3.21 | BSD-3-Clause (`BSD-3-Clause`) | Runtime | [上游项目/发行页](https://pypi.org/project/idna/3.21/) | `THIRD_PARTY_LICENSES/python/idna-3.21-1a9a4f0e3d47.md` | Verified |
| `iniconfig` | 2.3.1 | MIT (`MIT`) | Runtime + Test | [上游项目/发行页](https://github.com/pytest-dev/iniconfig) | `THIRD_PARTY_LICENSES/python/iniconfig-2.3.1-3409fa91f7ac.txt` | Verified |
| `numpy` | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 (`BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0`) | Runtime + Test | [上游项目/发行页](https://numpy.org) | `THIRD_PARTY_LICENSES/python/numpy-2.5.5-a804dff0ead9.txt`, `THIRD_PARTY_LICENSES/python/numpy-2.5.5-d78dbb208b80.txt`, `THIRD_PARTY_LICENSES/python/numpy-2.5.5-b4bc2f4fa1c9.md`, `THIRD_PARTY_LICENSES/python/numpy-2.5.5-d208152e2777.txt`, `THIRD_PARTY_LICENSES/python/numpy-2.5.5-b0fd592d4ead.txt`, `THIRD_PARTY_LICENSES/python/numpy-2.5.5-585483905b13.txt`, `THIRD_PARTY_LICENSES/python/numpy-2.5.5-a73297785353.md`, `THIRD_PARTY_LICENSES/python/numpy-2.5.5-aea41976c720.txt`, `THIRD_PARTY_LICENSES/python/numpy-2.5.5-d544761558b5.txt`, `THIRD_PARTY_LICENSES/python/numpy-2.5.5-cf5619f25b11.md`, `THIRD_PARTY_LICENSES/python/numpy-2.5.5-92c106998843.md`, `THIRD_PARTY_LICENSES/python/numpy-2.5.5-41190663b77b.md`, `THIRD_PARTY_LICENSES/python/numpy-2.5.5-322ac46d870c.md`, `THIRD_PARTY_LICENSES/python/numpy-2.5.5-28cad82ce137.md`, `THIRD_PARTY_LICENSES/python/numpy-2.5.5-454ec7350e47.md`, `THIRD_PARTY_LICENSES/python/numpy-2.5.5-19060ef465e1.txt`, `THIRD_PARTY_LICENSES/python/numpy-2.5.5-8db000e158c1.md` | Verified |
| `packaging` | 26.4 | Apache-2.0 (selected from distribution's Apache-2.0 OR BSD-2-Clause option) (`Apache-2.0`) | Runtime + Test | [上游项目/发行页](https://github.com/pypa/packaging) | `THIRD_PARTY_LICENSES/python/packaging-26.4-cad1ef5bd340.txt`, `THIRD_PARTY_LICENSES/python/packaging-26.4-0d542e0c8804.APACHE`, `THIRD_PARTY_LICENSES/python/packaging-26.4-b70e7e9b742f.BSD` | Verified |
| `pip` | 25.1.1 | MIT (`MIT`) | Tooling only (installer; not app/test dependency) | [上游项目/发行页](https://pip.pypa.io/) | `THIRD_PARTY_LICENSES/python/pip-25.1.1-634300a669d4.txt` | Verified |
| `pluggy` | 1.7.0 | MIT (`MIT`) | Runtime + Test | [上游项目/发行页](https://github.com/pytest-dev/pluggy) | `THIRD_PARTY_LICENSES/python/pluggy-1.7.0-d6b65e6c213a.txt` | Verified |
| `pydantic` | 2.14.4 | MIT (`MIT`) | Runtime | [上游项目/发行页](https://github.com/pydantic/pydantic) | `THIRD_PARTY_LICENSES/python/pydantic-2.14.4-a9e186f3ca16.txt` | Verified |
| `pydantic_core` | 2.50.5 | MIT (`MIT`) | Runtime | [上游项目/发行页](https://github.com/pydantic/pydantic) | `THIRD_PARTY_LICENSES/python/pydantic_core-2.50.5-fbe7f615f18d.txt` | Verified |
| `Pygments` | 2.21.0 | BSD-2-Clause (`BSD-2-Clause`) | Runtime + Test | [上游项目/发行页](https://pygments.org) | `THIRD_PARTY_LICENSES/python/Pygments-2.21.0-a9d66f1d526d.txt` | Verified |
| `pytest` | 9.2.0 | MIT (`MIT`) | Runtime + Test | [上游项目/发行页](https://docs.pytest.org/en/latest/) | `THIRD_PARTY_LICENSES/python/pytest-9.2.0-ca836a5f9ecc.txt` | Verified |
| `python-dotenv` | 1.2.4 | BSD-3-Clause (`BSD-3-Clause`) | Runtime | [上游项目/发行页](https://pypi.org/project/python-dotenv/1.2.4/) | `THIRD_PARTY_LICENSES/python/python-dotenv-1.2.4-80619b7049f0.txt` | Verified |
| `PyYAML` | 6.0.4 | MIT (`MIT`) | Runtime + Test | [上游项目/发行页](https://pyyaml.org/) | `THIRD_PARTY_LICENSES/python/PyYAML-6.0.4-8d3928f9dc44.txt` | Verified |
| `starlette` | 1.10.0 | BSD-3-Clause (`BSD-3-Clause`) | Runtime | [上游项目/发行页](https://github.com/Kludex/starlette) | `THIRD_PARTY_LICENSES/python/starlette-1.10.0-dcb95677a022.md` | Verified |
| `typing_extensions` | 4.16.0 | PSF-2.0 (`PSF-2.0`) | Runtime | [上游项目/发行页](https://pypi.org/project/typing-extensions/4.16.0/) | `THIRD_PARTY_LICENSES/python/typing_extensions-4.16.0-3b2f81fe21d1.txt` | Verified |
| `typing-inspection` | 0.4.5 | MIT (`MIT`) | Runtime | [上游项目/发行页](https://github.com/pydantic/typing-inspection) | `THIRD_PARTY_LICENSES/python/typing-inspection-0.4.5-804b59b25f2c.txt` | Verified |
| `uvicorn` | 0.42.0 | BSD-3-Clause (`BSD-3-Clause`) | Runtime | [上游项目/发行页](https://uvicorn.dev/) | `THIRD_PARTY_LICENSES/python/uvicorn-0.42.0-efe1acf3e62f.md` | Verified |
| `watchfiles` | 1.3.0 | MIT (`MIT`) | Runtime | [上游项目/发行页](https://github.com/samuelcolvin/watchfiles) | `THIRD_PARTY_LICENSES/python/watchfiles-1.3.0-2d40a03346bd.txt` | Verified |
| `websockets` | 17.4 | BSD-3-Clause (`BSD-3-Clause`) | Runtime | [上游项目/发行页](https://github.com/python-websockets/websockets) | `THIRD_PARTY_LICENSES/python/websockets-17.4-0f44514998ac.txt` | Verified |

## npm 依赖（版本匹配参考安装树）

下面的版本与候选 `package-lock.json` 中已安装平台的版本一致；本轮候选自身 `npm ci` 未成功建立 `node_modules`，因此该清单不代表候选安装回归已通过。二进制可选包若自身不带许可证文本，标明借用同版本上游主包许可证并保留待复核。

| Package | Version | License / SPDX | Role | 上游项目 / 来源 | 上游许可证文本 | 状态 |
|---|---:|---|---|---|---|---|
| `@babel/code-frame` | 7.29.7 | MIT (`MIT`) | Transitive | [上游项目](https://babel.dev/docs/en/next/babel-code-frame) | `THIRD_PARTY_LICENSES/npm/@babel-code-frame-7.29.7-117da2af0d4c.txt` | Verified |
| `@babel/compat-data` | 7.29.7 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/babel/babel.git) | `THIRD_PARTY_LICENSES/npm/@babel-compat-data-7.29.7-117da2af0d4c.txt` | Verified |
| `@babel/core` | 7.29.16 | MIT (`MIT`) | Transitive | [上游项目](https://babel.dev/docs/en/next/babel-core) | `THIRD_PARTY_LICENSES/npm/@babel-core-7.29.16-117da2af0d4c.txt` | Verified |
| `@babel/generator` | 7.29.16 | MIT (`MIT`) | Transitive | [上游项目](https://babel.dev/docs/en/next/babel-generator) | `THIRD_PARTY_LICENSES/npm/@babel-generator-7.29.16-117da2af0d4c.txt` | Verified |
| `@babel/helper-compilation-targets` | 7.29.13 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/babel/babel.git) | `THIRD_PARTY_LICENSES/npm/@babel-helper-compilation-targets-7.29.13-117da2af0d4c.txt` | Verified |
| `@babel/helper-globals` | 7.29.7 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/babel/babel.git) | `THIRD_PARTY_LICENSES/npm/@babel-helper-globals-7.29.7-117da2af0d4c.txt` | Verified |
| `@babel/helper-module-imports` | 7.29.7 | MIT (`MIT`) | Transitive | [上游项目](https://babel.dev/docs/en/next/babel-helper-module-imports) | `THIRD_PARTY_LICENSES/npm/@babel-helper-module-imports-7.29.7-117da2af0d4c.txt` | Verified |
| `@babel/helper-module-transforms` | 7.29.16 | MIT (`MIT`) | Transitive | [上游项目](https://babel.dev/docs/en/next/babel-helper-module-transforms) | `THIRD_PARTY_LICENSES/npm/@babel-helper-module-transforms-7.29.16-117da2af0d4c.txt` | Verified |
| `@babel/helper-plugin-utils` | 7.29.7 | MIT (`MIT`) | Transitive | [上游项目](https://babel.dev/docs/en/next/babel-helper-plugin-utils) | `THIRD_PARTY_LICENSES/npm/@babel-helper-plugin-utils-7.29.7-117da2af0d4c.txt` | Verified |
| `@babel/helper-string-parser` | 7.29.15 | MIT (`MIT`) | Transitive | [上游项目](https://babel.dev/docs/en/next/babel-helper-string-parser) | `THIRD_PARTY_LICENSES/npm/@babel-helper-string-parser-7.29.15-117da2af0d4c.txt` | Verified |
| `@babel/helper-validator-identifier` | 7.29.7 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/babel/babel.git) | `THIRD_PARTY_LICENSES/npm/@babel-helper-validator-identifier-7.29.7-117da2af0d4c.txt` | Verified |
| `@babel/helper-validator-option` | 7.29.7 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/babel/babel.git) | `THIRD_PARTY_LICENSES/npm/@babel-helper-validator-option-7.29.7-117da2af0d4c.txt` | Verified |
| `@babel/helpers` | 7.29.16 | MIT (`MIT`) | Transitive | [上游项目](https://babel.dev/docs/en/next/babel-helpers) | `THIRD_PARTY_LICENSES/npm/@babel-helpers-7.29.16-4be9d87b56a3.txt` | Verified |
| `@babel/parser` | 7.29.15 | MIT (`MIT`) | Transitive | [上游项目](https://babel.dev/docs/en/next/babel-parser) | `THIRD_PARTY_LICENSES/npm/@babel-parser-7.29.15-2e97627cb278.txt` | Verified |
| `@babel/plugin-transform-react-jsx-self` | 7.29.7 | MIT (`MIT`) | Transitive | [上游项目](https://babel.dev/docs/en/next/babel-plugin-transform-react-jsx-self) | `THIRD_PARTY_LICENSES/npm/@babel-plugin-transform-react-jsx-self-7.29.7-117da2af0d4c.txt` | Verified |
| `@babel/plugin-transform-react-jsx-source` | 7.29.7 | MIT (`MIT`) | Transitive | [上游项目](https://babel.dev/docs/en/next/babel-plugin-transform-react-jsx-source) | `THIRD_PARTY_LICENSES/npm/@babel-plugin-transform-react-jsx-source-7.29.7-117da2af0d4c.txt` | Verified |
| `@babel/template` | 7.29.7 | MIT (`MIT`) | Transitive | [上游项目](https://babel.dev/docs/en/next/babel-template) | `THIRD_PARTY_LICENSES/npm/@babel-template-7.29.7-117da2af0d4c.txt` | Verified |
| `@babel/traverse` | 7.29.16 | MIT (`MIT`) | Transitive | [上游项目](https://babel.dev/docs/en/next/babel-traverse) | `THIRD_PARTY_LICENSES/npm/@babel-traverse-7.29.16-117da2af0d4c.txt` | Verified |
| `@babel/types` | 7.29.15 | MIT (`MIT`) | Transitive | [上游项目](https://babel.dev/docs/en/next/babel-types) | `THIRD_PARTY_LICENSES/npm/@babel-types-7.29.15-117da2af0d4c.txt` | Verified |
| `@esbuild/win32-x64` | 0.27.7 | MIT（esbuild v0.27.7 上游许可适用于平台二进制包；平台包发行目录未附单独文本） | Transitive | [esbuild v0.27.7 LICENSE](https://github.com/evanw/esbuild/blob/v0.27.7/LICENSE.md) | `THIRD_PARTY_LICENSES/npm/@esbuild-win32-x64-0.27.7-b40ec5baec7b.md` | Verified with Conditions |
| `@jridgewell/gen-mapping` | 0.3.13 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/jridgewell/sourcemaps/tree/main/packages/gen-mapping) | `THIRD_PARTY_LICENSES/npm/@jridgewell-gen-mapping-0.3.13-769d154fbde3.txt` | Verified |
| `@jridgewell/remapping` | 2.3.5 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/jridgewell/sourcemaps/tree/main/packages/remapping) | `THIRD_PARTY_LICENSES/npm/@jridgewell-remapping-2.3.5-769d154fbde3.txt` | Verified |
| `@jridgewell/resolve-uri` | 3.1.3 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/jridgewell/resolve-uri) | `THIRD_PARTY_LICENSES/npm/@jridgewell-resolve-uri-3.1.3-b8778b155bfd.txt` | Verified |
| `@jridgewell/sourcemap-codec` | 1.6.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/jridgewell/sourcemaps/tree/main/packages/sourcemap-codec) | `THIRD_PARTY_LICENSES/npm/@jridgewell-sourcemap-codec-1.6.0-769d154fbde3.txt` | Verified |
| `@jridgewell/trace-mapping` | 0.3.31 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/jridgewell/sourcemaps/tree/main/packages/trace-mapping) | `THIRD_PARTY_LICENSES/npm/@jridgewell-trace-mapping-0.3.31-769d154fbde3.txt` | Verified |
| `@parcel/watcher` | 2.6.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/parcel-bundler/watcher.git) | `THIRD_PARTY_LICENSES/npm/@parcel-watcher-2.6.0-5cfba9d57112.txt` | Verified |
| `@parcel/watcher-win32-x64` | 2.6.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/parcel-bundler/watcher.git) | `THIRD_PARTY_LICENSES/npm/@parcel-watcher-win32-x64-2.6.0-5cfba9d57112.txt` | Verified |
| `@playwright/test` | 1.58.2 | Apache-2.0 (`Apache-2.0`) | Development | [上游项目](https://playwright.dev) | `THIRD_PARTY_LICENSES/npm/@playwright-test-1.58.2-45873d00a0dd.txt`, `THIRD_PARTY_LICENSES/npm/@playwright-test-1.58.2-6d602191187b.txt` | Verified |
| `@rolldown/pluginutils` | 1.0.0-rc.3 | MIT (`MIT`) | Transitive | [上游项目](https://rolldown.rs/) | `THIRD_PARTY_LICENSES/npm/@rolldown-pluginutils-1.0.0-rc.3-23ecfff35a5a.txt` | Verified |
| `@rollup/rollup-win32-x64-gnu` | 4.69.2 | MIT (`MIT`) | Transitive | [上游项目](https://rollupjs.org/) | `THIRD_PARTY_LICENSES/npm/@rollup-rollup-win32-x64-gnu-4.69.2-7e17e6b772ee.md` | Verified |
| `@rollup/rollup-win32-x64-msvc` | 4.69.2 | MIT (`MIT`) | Transitive | [上游项目](https://rollupjs.org/) | `THIRD_PARTY_LICENSES/npm/@rollup-rollup-win32-x64-msvc-4.69.2-7e17e6b772ee.md` | Verified |
| `@scarf/scarf` | 1.4.0 | Apache-2.0 (`Apache-2.0`) | Transitive | [上游项目](https://github.com/scarf-sh/scarf-js) | `THIRD_PARTY_LICENSES/npm/@scarf-scarf-1.4.0-cb478cc91218.txt` | Verified |
| `@types/argparse` | 2.0.17 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/argparse) | `THIRD_PARTY_LICENSES/npm/@types-argparse-2.0.17-c2cfccb812fe.txt` | Verified |
| `@types/babel__core` | 7.20.5 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/babel__core) | `THIRD_PARTY_LICENSES/npm/@types-babel__core-7.20.5-c2cfccb812fe.txt` | Verified |
| `@types/babel__generator` | 7.27.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/babel__generator) | `THIRD_PARTY_LICENSES/npm/@types-babel__generator-7.27.0-c2cfccb812fe.txt` | Verified |
| `@types/babel__template` | 7.4.4 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/babel__template) | `THIRD_PARTY_LICENSES/npm/@types-babel__template-7.4.4-c2cfccb812fe.txt` | Verified |
| `@types/babel__traverse` | 7.28.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/babel__traverse) | `THIRD_PARTY_LICENSES/npm/@types-babel__traverse-7.28.0-c2cfccb812fe.txt` | Verified |
| `@types/benchmark` | 2.1.5 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/benchmark) | `THIRD_PARTY_LICENSES/npm/@types-benchmark-2.1.5-c2cfccb812fe.txt` | Verified |
| `@types/body-parser` | 2.2.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/body-parser) | `THIRD_PARTY_LICENSES/npm/@types-body-parser-2.2.0-c2cfccb812fe.txt` | Verified |
| `@types/compression` | 1.8.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/compression) | `THIRD_PARTY_LICENSES/npm/@types-compression-1.8.1-c2cfccb812fe.txt` | Verified |
| `@types/connect` | 3.4.38 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/connect) | `THIRD_PARTY_LICENSES/npm/@types-connect-3.4.38-c2cfccb812fe.txt` | Verified |
| `@types/debug` | 4.1.13 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/debug) | `THIRD_PARTY_LICENSES/npm/@types-debug-4.1.13-c2cfccb812fe.txt` | Verified |
| `@types/estree` | 1.0.11 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/estree) | `THIRD_PARTY_LICENSES/npm/@types-estree-1.0.11-c2cfccb812fe.txt` | Verified |
| `@types/estree-jsx` | 1.0.5 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/estree-jsx) | `THIRD_PARTY_LICENSES/npm/@types-estree-jsx-1.0.5-c2cfccb812fe.txt` | Verified |
| `@types/express` | 5.0.6 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/express) | `THIRD_PARTY_LICENSES/npm/@types-express-5.0.6-c2cfccb812fe.txt` | Verified |
| `@types/express-serve-static-core` | 5.1.3 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/express-serve-static-core) | `THIRD_PARTY_LICENSES/npm/@types-express-serve-static-core-5.1.3-c2cfccb812fe.txt` | Verified |
| `@types/hast` | 3.0.5 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/hast) | `THIRD_PARTY_LICENSES/npm/@types-hast-3.0.5-c2cfccb812fe.txt` | Verified |
| `@types/http-errors` | 2.0.5 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/http-errors) | `THIRD_PARTY_LICENSES/npm/@types-http-errors-2.0.5-c2cfccb812fe.txt` | Verified |
| `@types/mdast` | 4.0.4 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/mdast) | `THIRD_PARTY_LICENSES/npm/@types-mdast-4.0.4-c2cfccb812fe.txt` | Verified |
| `@types/ms` | 2.1.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/ms) | `THIRD_PARTY_LICENSES/npm/@types-ms-2.1.0-c2cfccb812fe.txt` | Verified |
| `@types/node` | 22.20.7 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/node) | `THIRD_PARTY_LICENSES/npm/@types-node-22.20.7-c2cfccb812fe.txt` | Verified |
| `@types/qs` | 6.15.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/qs) | `THIRD_PARTY_LICENSES/npm/@types-qs-6.15.1-c2cfccb812fe.txt` | Verified |
| `@types/range-parser` | 1.2.7 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/range-parser) | `THIRD_PARTY_LICENSES/npm/@types-range-parser-1.2.7-c2cfccb812fe.txt` | Verified |
| `@types/react` | 19.2.14 | MIT (`MIT`) | Development | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/react) | `THIRD_PARTY_LICENSES/npm/@types-react-19.2.14-c2cfccb812fe.txt` | Verified |
| `@types/react-dom` | 19.2.3 | MIT (`MIT`) | Development | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/react-dom) | `THIRD_PARTY_LICENSES/npm/@types-react-dom-19.2.3-c2cfccb812fe.txt` | Verified |
| `@types/send` | 1.2.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/send) | `THIRD_PARTY_LICENSES/npm/@types-send-1.2.1-c2cfccb812fe.txt` | Verified |
| `@types/serve-static` | 2.2.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/serve-static) | `THIRD_PARTY_LICENSES/npm/@types-serve-static-2.2.0-c2cfccb812fe.txt` | Verified |
| `@types/swagger-ui-dist` | 3.30.6 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/swagger-ui-dist) | `THIRD_PARTY_LICENSES/npm/@types-swagger-ui-dist-3.30.6-c2cfccb812fe.txt` | Verified |
| `@types/unist` | 3.0.3 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/unist) | `THIRD_PARTY_LICENSES/npm/@types-unist-3.0.3-c2cfccb812fe.txt` | Verified |
| `@ungap/structured-clone` | 1.4.0 | ISC (`ISC`) | Transitive | [上游项目](https://github.com/ungap/structured-clone#readme) | `THIRD_PARTY_LICENSES/npm/@ungap-structured-clone-1.4.0-dc6d4961d8b6.txt` | Verified |
| `@vitejs/plugin-react` | 5.2.0 | MIT (`MIT`) | Development | [上游项目](https://github.com/vitejs/vite-plugin-react/tree/main/packages/plugin-react#readme) | `THIRD_PARTY_LICENSES/npm/@vitejs-plugin-react-5.2.0-29b68325fe02.txt` | Verified |
| `accepts` | 2.0.0 | MIT (`MIT`) | Transitive | jshttp/accepts | `THIRD_PARTY_LICENSES/npm/accepts-2.0.0-71f83c4c0621.txt` | Verified |
| `negotiator` | 1.1.0 | MIT (`MIT`) | Transitive | jshttp/negotiator | `THIRD_PARTY_LICENSES/npm/negotiator-1.1.0-553d4d20029a.txt` | Verified |
| `argparse` | 2.0.1 | Python-2.0 (`Python-2.0`) | Transitive | nodeca/argparse | `THIRD_PARTY_LICENSES/npm/argparse-2.0.1-de4d1f2d2ad5.txt` | Verified |
| `bail` | 2.0.2 | MIT (`MIT`) | Transitive | wooorm/bail | `THIRD_PARTY_LICENSES/npm/bail-2.0.2-63cb98b3f6ab.txt` | Verified |
| `baseline-browser-mapping` | 2.11.41 | Apache-2.0 (`Apache-2.0`) | Transitive | [上游项目](https://github.com/web-platform-dx/baseline-browser-mapping) | `THIRD_PARTY_LICENSES/npm/baseline-browser-mapping-2.11.41-c71d239df917.txt` | Verified |
| `body-parser` | 2.4.0 | MIT (`MIT`) | Transitive | expressjs/body-parser | `THIRD_PARTY_LICENSES/npm/body-parser-2.4.0-23d466b1b134.txt` | Verified |
| `browserslist` | 4.29.6 | MIT (`MIT`) | Transitive | browserslist/browserslist | `THIRD_PARTY_LICENSES/npm/browserslist-4.29.6-21c2679a63d7.txt` | Verified |
| `bytes` | 3.1.2 | MIT (`MIT`) | Transitive | visionmedia/bytes.js | `THIRD_PARTY_LICENSES/npm/bytes-3.1.2-e3b44af06661.txt` | Verified |
| `call-bind-apply-helpers` | 1.0.2 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/ljharb/call-bind-apply-helpers#readme) | `THIRD_PARTY_LICENSES/npm/call-bind-apply-helpers-1.0.2-5e325595b4ea.txt` | Verified |
| `call-bound` | 1.0.4 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/ljharb/call-bound#readme) | `THIRD_PARTY_LICENSES/npm/call-bound-1.0.4-5e325595b4ea.txt` | Verified |
| `caniuse-lite` | 1.0.30001829 | CC-BY-4.0（Content / Data License） | Transitive / build tooling | [上游项目及署名说明](https://github.com/browserslist/caniuse-lite) | `THIRD_PARTY_LICENSES/npm/caniuse-lite-1.0.30001829-fd3a263fe19e.txt` | Verified with Attribution |
| `ccount` | 2.0.1 | MIT (`MIT`) | Transitive | wooorm/ccount | `THIRD_PARTY_LICENSES/npm/ccount-2.0.1-63cb98b3f6ab.txt` | Verified |
| `character-entities` | 2.0.2 | MIT (`MIT`) | Transitive | wooorm/character-entities | `THIRD_PARTY_LICENSES/npm/character-entities-2.0.2-63cb98b3f6ab.txt` | Verified |
| `character-entities-html4` | 2.1.0 | MIT (`MIT`) | Transitive | wooorm/character-entities-html4 | `THIRD_PARTY_LICENSES/npm/character-entities-html4-2.1.0-63cb98b3f6ab.txt` | Verified |
| `character-entities-legacy` | 3.0.0 | MIT (`MIT`) | Transitive | wooorm/character-entities-legacy | `THIRD_PARTY_LICENSES/npm/character-entities-legacy-3.0.0-63cb98b3f6ab.txt` | Verified |
| `character-reference-invalid` | 2.0.1 | MIT (`MIT`) | Transitive | wooorm/character-reference-invalid | `THIRD_PARTY_LICENSES/npm/character-reference-invalid-2.0.1-63cb98b3f6ab.txt` | Verified |
| `chokidar` | 4.0.3 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/paulmillr/chokidar) | `THIRD_PARTY_LICENSES/npm/chokidar-4.0.3-bdfd5e0edb60.txt` | Verified |
| `comma-separated-tokens` | 2.0.3 | MIT (`MIT`) | Transitive | wooorm/comma-separated-tokens | `THIRD_PARTY_LICENSES/npm/comma-separated-tokens-2.0.3-ca4662cb5d1b.txt` | Verified |
| `compressible` | 2.0.18 | MIT (`MIT`) | Transitive | jshttp/compressible | `THIRD_PARTY_LICENSES/npm/compressible-2.0.18-b6be1b6c4e8c.txt` | Verified |
| `compression` | 1.8.2 | MIT (`MIT`) | Transitive | expressjs/compression | `THIRD_PARTY_LICENSES/npm/compression-1.8.2-23d466b1b134.txt` | Verified |
| `debug` | 2.6.9 | MIT (`MIT`) | Transitive | git://github.com/visionmedia/debug.git | `THIRD_PARTY_LICENSES/npm/debug-2.6.9-98c970de440d.txt` | Verified |
| `ms` | 2.0.0 | MIT (`MIT`) | Transitive | zeit/ms | `THIRD_PARTY_LICENSES/npm/ms-2.0.0-6652830c2607.md` | Verified |
| `content-disposition` | 2.0.1 | MIT (`MIT`) | Transitive | jshttp/content-disposition | `THIRD_PARTY_LICENSES/npm/content-disposition-2.0.1-bd47ce7b88c7.txt` | Verified |
| `content-type` | 2.1.0 | MIT (`MIT`) | Transitive | jshttp/content-type | `THIRD_PARTY_LICENSES/npm/content-type-2.1.0-257aed989141.txt` | Verified |
| `convert-source-map` | 2.0.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/thlorenz/convert-source-map) | `THIRD_PARTY_LICENSES/npm/convert-source-map-2.0.0-1fa6ee8bb95a.txt` | Verified |
| `cookie` | 0.7.2 | MIT (`MIT`) | Transitive | jshttp/cookie | `THIRD_PARTY_LICENSES/npm/cookie-0.7.2-c02110eedc16.txt` | Verified |
| `cookie-signature` | 1.2.2 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/visionmedia/node-cookie-signature.git) | `THIRD_PARTY_LICENSES/npm/cookie-signature-1.2.2-0dd4e4733348.txt` | Verified |
| `cors` | 2.8.6 | MIT (`MIT`) | Transitive | expressjs/cors | `THIRD_PARTY_LICENSES/npm/cors-2.8.6-1aa9a12863ee.txt` | Verified |
| `csstype` | 3.2.4 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/frenic/csstype) | `THIRD_PARTY_LICENSES/npm/csstype-3.2.4-11d55bd4541c.txt` | Verified |
| `debug` | 4.4.3 | MIT (`MIT`) | Transitive | git://github.com/debug-js/debug.git | `THIRD_PARTY_LICENSES/npm/debug-4.4.3-3a61c6c96caf.txt` | Verified |
| `decode-named-character-reference` | 1.3.0 | MIT (`MIT`) | Transitive | wooorm/decode-named-character-reference | `THIRD_PARTY_LICENSES/npm/decode-named-character-reference-1.3.0-dd1081884a92.txt` | Verified |
| `depd` | 2.0.0 | MIT (`MIT`) | Transitive | dougwilson/nodejs-depd | `THIRD_PARTY_LICENSES/npm/depd-2.0.0-bd134b41da59.txt` | Verified |
| `dequal` | 2.0.3 | MIT (`MIT`) | Transitive | lukeed/dequal | `THIRD_PARTY_LICENSES/npm/dequal-2.0.3-306fa513e39b.txt` | Verified |
| `destroy` | 1.2.0 | MIT (`MIT`) | Transitive | stream-utils/destroy | `THIRD_PARTY_LICENSES/npm/destroy-1.2.0-ffe370c8785b.txt` | Verified |
| `detect-libc` | 2.1.2 | Apache-2.0 (`Apache-2.0`) | Transitive | git://github.com/lovell/detect-libc.git | `THIRD_PARTY_LICENSES/npm/detect-libc-2.1.2-b40930bbcf80.txt` | Verified |
| `devlop` | 1.1.0 | MIT (`MIT`) | Transitive | wooorm/devlop | `THIRD_PARTY_LICENSES/npm/devlop-1.1.0-6f296a5eccc1.txt` | Verified |
| `dunder-proto` | 1.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/es-shims/dunder-proto#readme) | `THIRD_PARTY_LICENSES/npm/dunder-proto-1.0.1-2b770a704c15.txt` | Verified |
| `ee-first` | 1.1.1 | MIT (`MIT`) | Transitive | jonathanong/ee-first | `THIRD_PARTY_LICENSES/npm/ee-first-1.1.1-965ef284f7f4.txt` | Verified |
| `electron-to-chromium` | 1.5.496 | ISC (`ISC`) | Transitive | [上游项目](https://github.com/Kilian/electron-to-chromium) | `THIRD_PARTY_LICENSES/npm/electron-to-chromium-1.5.496-25ba5c59dad3.txt` | Verified |
| `encodeurl` | 2.0.3 | MIT (`MIT`) | Transitive | pillarjs/encodeurl | `THIRD_PARTY_LICENSES/npm/encodeurl-2.0.3-7585ea7bba61.txt` | Verified |
| `es-define-property` | 1.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/ljharb/es-define-property#readme) | `THIRD_PARTY_LICENSES/npm/es-define-property-1.0.1-5e325595b4ea.txt` | Verified |
| `es-errors` | 1.3.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/ljharb/es-errors#readme) | `THIRD_PARTY_LICENSES/npm/es-errors-1.3.0-5e325595b4ea.txt` | Verified |
| `es-object-atoms` | 1.1.2 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/ljharb/es-object-atoms#readme) | `THIRD_PARTY_LICENSES/npm/es-object-atoms-1.1.2-5e325595b4ea.txt` | Verified |
| `esbuild` | 0.27.7 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/evanw/esbuild) | `THIRD_PARTY_LICENSES/npm/esbuild-0.27.7-b40ec5baec7b.md` | Verified |
| `escalade` | 3.2.0 | MIT (`MIT`) | Transitive | lukeed/escalade | `THIRD_PARTY_LICENSES/npm/escalade-3.2.0-9a9edad7baae.txt` | Verified |
| `escape-html` | 1.0.3 | MIT (`MIT`) | Transitive | component/escape-html | `THIRD_PARTY_LICENSES/npm/escape-html-1.0.3-255aa557a1f5.txt` | Verified |
| `escape-string-regexp` | 5.0.0 | MIT (`MIT`) | Transitive | sindresorhus/escape-string-regexp | `THIRD_PARTY_LICENSES/npm/escape-string-regexp-5.0.0-5c932d88256b.txt` | Verified |
| `estree-util-is-identifier-name` | 3.0.0 | MIT (`MIT`) | Transitive | syntax-tree/estree-util-is-identifier-name | `THIRD_PARTY_LICENSES/npm/estree-util-is-identifier-name-3.0.0-536804b3adbf.txt` | Verified |
| `etag` | 1.8.1 | MIT (`MIT`) | Transitive | jshttp/etag | `THIRD_PARTY_LICENSES/npm/etag-1.8.1-a7996721249a.txt` | Verified |
| `express` | 5.3.0 | MIT (`MIT`) | Transitive | [上游项目](https://expressjs.com/) | `THIRD_PARTY_LICENSES/npm/express-5.3.0-95a5762890e5.txt` | Verified |
| `extend` | 3.0.2 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/justmoon/node-extend.git) | `THIRD_PARTY_LICENSES/npm/extend-3.0.2-97af7428f93a.txt` | Verified |
| `fdir` | 6.5.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/thecodrr/fdir#readme) | `THIRD_PARTY_LICENSES/npm/fdir-6.5.0-9a39f2aadab1.txt` | Verified |
| `finalhandler` | 2.1.1 | MIT (`MIT`) | Transitive | pillarjs/finalhandler | `THIRD_PARTY_LICENSES/npm/finalhandler-2.1.1-47dcccf62bf4.txt` | Verified |
| `forwarded` | 0.2.0 | MIT (`MIT`) | Transitive | jshttp/forwarded | `THIRD_PARTY_LICENSES/npm/forwarded-0.2.0-bd47ce7b88c7.txt` | Verified |
| `fp-ts` | 2.16.11 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/gcanti/fp-ts) | `THIRD_PARTY_LICENSES/npm/fp-ts-2.16.11-8a505a21f380.txt` | Verified |
| `fresh` | 2.0.0 | MIT (`MIT`) | Transitive | jshttp/fresh | `THIRD_PARTY_LICENSES/npm/fresh-2.0.0-a0ec0dab16b3.txt` | Verified |
| `function-bind` | 1.1.2 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/Raynos/function-bind) | `THIRD_PARTY_LICENSES/npm/function-bind-1.1.2-773e131a7684.txt` | Verified |
| `gensync` | 1.0.0-beta.2 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/loganfsmyth/gensync) | `THIRD_PARTY_LICENSES/npm/gensync-1.0.0-beta.2-e3a956681ee0.txt` | Verified |
| `get-intrinsic` | 1.3.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/ljharb/get-intrinsic#readme) | `THIRD_PARTY_LICENSES/npm/get-intrinsic-1.3.0-39c5ec504cf6.txt` | Verified |
| `get-proto` | 1.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/ljharb/get-proto#readme) | `THIRD_PARTY_LICENSES/npm/get-proto-1.0.1-be46ce1e3b04.txt` | Verified |
| `gopd` | 1.2.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/ljharb/gopd#readme) | `THIRD_PARTY_LICENSES/npm/gopd-1.2.0-d90bf0a089da.txt` | Verified |
| `h264-mp4-encoder` | 1.0.12 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/TrevorSundberg/h264-mp4-encoder#readme) | `THIRD_PARTY_LICENSES/npm/h264-mp4-encoder-1.0.12-05f71440b962.md` | Verified |
| `has-symbols` | 1.1.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/ljharb/has-symbols#readme) | `THIRD_PARTY_LICENSES/npm/has-symbols-1.1.0-206c1adcf206.txt` | Verified |
| `hasown` | 2.0.4 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/inspect-js/hasOwn#readme) | `THIRD_PARTY_LICENSES/npm/hasown-2.0.4-bf9b0d665be2.txt` | Verified |
| `hast-util-to-jsx-runtime` | 2.3.7 | MIT (`MIT`) | Transitive | syntax-tree/hast-util-to-jsx-runtime | `THIRD_PARTY_LICENSES/npm/hast-util-to-jsx-runtime-2.3.7-dd1081884a92.txt` | Verified |
| `hast-util-whitespace` | 3.0.0 | MIT (`MIT`) | Transitive | syntax-tree/hast-util-whitespace | `THIRD_PARTY_LICENSES/npm/hast-util-whitespace-3.0.0-ca4662cb5d1b.txt` | Verified |
| `html-url-attributes` | 3.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/rehypejs/rehype-minify/tree/main/packages/html-url-attributes) | `THIRD_PARTY_LICENSES/npm/html-url-attributes-3.0.1-e18cf5173e92.txt` | Verified |
| `http-errors` | 2.0.1 | MIT (`MIT`) | Transitive | jshttp/http-errors | `THIRD_PARTY_LICENSES/npm/http-errors-2.0.1-dcb94ff9b1e0.txt` | Verified |
| `iconv-lite` | 0.7.3 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/pillarjs/iconv-lite) | `THIRD_PARTY_LICENSES/npm/iconv-lite-0.7.3-ac779f7314c7.txt` | Verified |
| `immutable` | 5.2.1 | MIT (`MIT`) | Transitive | [上游项目](https://immutable-js.com) | `THIRD_PARTY_LICENSES/npm/immutable-5.2.1-784fd7232e10.txt` | Verified |
| `inherits` | 2.0.4 | ISC (`ISC`) | Transitive | git://github.com/isaacs/inherits | `THIRD_PARTY_LICENSES/npm/inherits-2.0.4-5ffe28e7ade7.txt` | Verified |
| `inline-style-parser` | 0.2.9 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/remarkablemark/inline-style-parser) | `THIRD_PARTY_LICENSES/npm/inline-style-parser-0.2.9-395c95f20598.txt` | Verified |
| `io-ts` | 2.2.22 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/gcanti/io-ts) | `THIRD_PARTY_LICENSES/npm/io-ts-2.2.22-52f370a37c4d.txt` | Verified |
| `ipaddr.js` | 1.9.1 | MIT (`MIT`) | Transitive | git://github.com/whitequark/ipaddr.js | `THIRD_PARTY_LICENSES/npm/ipaddr.js-1.9.1-62568a2d1337.txt` | Verified |
| `is-alphabetical` | 2.0.1 | MIT (`MIT`) | Transitive | wooorm/is-alphabetical | `THIRD_PARTY_LICENSES/npm/is-alphabetical-2.0.1-ca4662cb5d1b.txt` | Verified |
| `is-alphanumerical` | 2.0.1 | MIT (`MIT`) | Transitive | wooorm/is-alphanumerical | `THIRD_PARTY_LICENSES/npm/is-alphanumerical-2.0.1-ca4662cb5d1b.txt` | Verified |
| `is-decimal` | 2.0.1 | MIT (`MIT`) | Transitive | wooorm/is-decimal | `THIRD_PARTY_LICENSES/npm/is-decimal-2.0.1-ca4662cb5d1b.txt` | Verified |
| `is-extglob` | 2.1.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/jonschlinkert/is-extglob) | `THIRD_PARTY_LICENSES/npm/is-extglob-2.1.1-73b5283588ba.txt` | Verified |
| `is-glob` | 4.0.3 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromatch/is-glob) | `THIRD_PARTY_LICENSES/npm/is-glob-4.0.3-4cd903859549.txt` | Verified |
| `is-hexadecimal` | 2.0.1 | MIT (`MIT`) | Transitive | wooorm/is-hexadecimal | `THIRD_PARTY_LICENSES/npm/is-hexadecimal-2.0.1-ca4662cb5d1b.txt` | Verified |
| `is-plain-obj` | 4.1.0 | MIT (`MIT`) | Transitive | sindresorhus/is-plain-obj | `THIRD_PARTY_LICENSES/npm/is-plain-obj-4.1.0-5c932d88256b.txt` | Verified |
| `is-promise` | 4.0.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/then/is-promise.git) | `THIRD_PARTY_LICENSES/npm/is-promise-4.0.0-44191656d296.txt` | Verified |
| `js-tokens` | 4.0.0 | MIT (`MIT`) | Transitive | lydell/js-tokens | `THIRD_PARTY_LICENSES/npm/js-tokens-4.0.0-2213d91c6062.txt` | Verified |
| `jsesc` | 3.1.0 | MIT (`MIT`) | Transitive | [上游项目](https://mths.be/jsesc) | `THIRD_PARTY_LICENSES/npm/jsesc-3.1.0-483acb265f18.txt` | Verified |
| `json5` | 2.2.3 | MIT (`MIT`) | Transitive | http://json5.org/ | `THIRD_PARTY_LICENSES/npm/json5-2.2.3-53e59feb1305.md` | Verified |
| `longest-streak` | 3.1.0 | MIT (`MIT`) | Transitive | wooorm/longest-streak | `THIRD_PARTY_LICENSES/npm/longest-streak-3.1.0-9f084fac69d8.txt` | Verified |
| `lru-cache` | 5.1.1 | ISC (`ISC`) | Transitive | git://github.com/isaacs/node-lru-cache.git | `THIRD_PARTY_LICENSES/npm/lru-cache-5.1.1-4ec3d4c66cd8.txt` | Verified |
| `markdown-table` | 3.1.0 | MIT (`MIT`) | Transitive | wooorm/markdown-table | `THIRD_PARTY_LICENSES/npm/markdown-table-3.1.0-dd1081884a92.txt` | Verified |
| `math-intrinsics` | 1.1.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/es-shims/math-intrinsics#readme) | `THIRD_PARTY_LICENSES/npm/math-intrinsics-1.1.0-2b770a704c15.txt` | Verified |
| `mdast-util-find-and-replace` | 3.0.5 | MIT (`MIT`) | Transitive | syntax-tree/mdast-util-find-and-replace | `THIRD_PARTY_LICENSES/npm/mdast-util-find-and-replace-3.0.5-dd1081884a92.txt` | Verified |
| `mdast-util-from-markdown` | 2.1.0 | MIT (`MIT`) | Transitive | syntax-tree/mdast-util-from-markdown | `THIRD_PARTY_LICENSES/npm/mdast-util-from-markdown-2.1.0-dd1081884a92.txt` | Verified |
| `mdast-util-gfm` | 3.1.0 | MIT (`MIT`) | Transitive | syntax-tree/mdast-util-gfm | `THIRD_PARTY_LICENSES/npm/mdast-util-gfm-3.1.0-dd1081884a92.txt` | Verified |
| `mdast-util-gfm-autolink-literal` | 2.1.2 | MIT (`MIT`) | Transitive | syntax-tree/mdast-util-gfm-autolink-literal | `THIRD_PARTY_LICENSES/npm/mdast-util-gfm-autolink-literal-2.1.2-dd1081884a92.txt` | Verified |
| `mdast-util-gfm-footnote` | 2.1.0 | MIT (`MIT`) | Transitive | syntax-tree/mdast-util-gfm-footnote | `THIRD_PARTY_LICENSES/npm/mdast-util-gfm-footnote-2.1.0-dd1081884a92.txt` | Verified |
| `mdast-util-gfm-strikethrough` | 2.0.1 | MIT (`MIT`) | Transitive | syntax-tree/mdast-util-gfm-strikethrough | `THIRD_PARTY_LICENSES/npm/mdast-util-gfm-strikethrough-2.0.1-dd1081884a92.txt` | Verified |
| `mdast-util-gfm-table` | 2.0.1 | MIT (`MIT`) | Transitive | syntax-tree/mdast-util-gfm-table | `THIRD_PARTY_LICENSES/npm/mdast-util-gfm-table-2.0.1-dd1081884a92.txt` | Verified |
| `mdast-util-gfm-task-list-item` | 2.0.1 | MIT (`MIT`) | Transitive | syntax-tree/mdast-util-gfm-task-list-item | `THIRD_PARTY_LICENSES/npm/mdast-util-gfm-task-list-item-2.0.1-dd1081884a92.txt` | Verified |
| `mdast-util-mdx-expression` | 2.0.1 | MIT (`MIT`) | Transitive | syntax-tree/mdast-util-mdx-expression | `THIRD_PARTY_LICENSES/npm/mdast-util-mdx-expression-2.0.1-536804b3adbf.txt` | Verified |
| `mdast-util-mdx-jsx` | 3.2.2 | MIT (`MIT`) | Transitive | syntax-tree/mdast-util-mdx-jsx | `THIRD_PARTY_LICENSES/npm/mdast-util-mdx-jsx-3.2.2-dd1081884a92.txt` | Verified |
| `mdast-util-mdxjs-esm` | 2.0.1 | MIT (`MIT`) | Transitive | syntax-tree/mdast-util-mdxjs-esm | `THIRD_PARTY_LICENSES/npm/mdast-util-mdxjs-esm-2.0.1-536804b3adbf.txt` | Verified |
| `mdast-util-phrasing` | 4.1.0 | MIT (`MIT`) | Transitive | syntax-tree/mdast-util-phrasing | `THIRD_PARTY_LICENSES/npm/mdast-util-phrasing-4.1.0-b6d1a4e1831b.txt` | Verified |
| `mdast-util-to-hast` | 13.2.2 | MIT (`MIT`) | Transitive | syntax-tree/mdast-util-to-hast | `THIRD_PARTY_LICENSES/npm/mdast-util-to-hast-13.2.2-dd1081884a92.txt` | Verified |
| `mdast-util-to-markdown` | 2.2.5 | MIT (`MIT`) | Transitive | syntax-tree/mdast-util-to-markdown | `THIRD_PARTY_LICENSES/npm/mdast-util-to-markdown-2.2.5-dd1081884a92.txt` | Verified |
| `mdast-util-to-string` | 4.0.0 | MIT (`MIT`) | Transitive | syntax-tree/mdast-util-to-string | `THIRD_PARTY_LICENSES/npm/mdast-util-to-string-4.0.0-63cb98b3f6ab.txt` | Verified |
| `media-typer` | 1.1.1 | MIT (`MIT`) | Transitive | jshttp/media-typer | `THIRD_PARTY_LICENSES/npm/media-typer-1.1.1-bd47ce7b88c7.txt` | Verified |
| `merge-descriptors` | 2.0.0 | MIT (`MIT`) | Transitive | sindresorhus/merge-descriptors | `THIRD_PARTY_LICENSES/npm/merge-descriptors-2.0.0-70b126abc64d.txt` | Verified |
| `micromark` | 4.0.3 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark) | `THIRD_PARTY_LICENSES/npm/micromark-4.0.3-dd1081884a92.txt` | Verified |
| `micromark-core-commonmark` | 2.0.4 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-core-commonmark) | `THIRD_PARTY_LICENSES/npm/micromark-core-commonmark-2.0.4-dd1081884a92.txt` | Verified |
| `micromark-extension-gfm` | 3.0.0 | MIT (`MIT`) | Transitive | micromark/micromark-extension-gfm | `THIRD_PARTY_LICENSES/npm/micromark-extension-gfm-3.0.0-536804b3adbf.txt` | Verified |
| `micromark-extension-gfm-autolink-literal` | 2.1.0 | MIT (`MIT`) | Transitive | micromark/micromark-extension-gfm-autolink-literal | `THIRD_PARTY_LICENSES/npm/micromark-extension-gfm-autolink-literal-2.1.0-536804b3adbf.txt` | Verified |
| `micromark-extension-gfm-footnote` | 2.1.0 | MIT (`MIT`) | Transitive | micromark/micromark-extension-gfm-footnote | `THIRD_PARTY_LICENSES/npm/micromark-extension-gfm-footnote-2.1.0-807a88522a85.txt` | Verified |
| `micromark-extension-gfm-strikethrough` | 2.1.0 | MIT (`MIT`) | Transitive | micromark/micromark-extension-gfm-strikethrough | `THIRD_PARTY_LICENSES/npm/micromark-extension-gfm-strikethrough-2.1.0-536804b3adbf.txt` | Verified |
| `micromark-extension-gfm-table` | 2.1.2 | MIT (`MIT`) | Transitive | micromark/micromark-extension-gfm-table | `THIRD_PARTY_LICENSES/npm/micromark-extension-gfm-table-2.1.2-dd1081884a92.txt` | Verified |
| `micromark-extension-gfm-tagfilter` | 2.0.0 | MIT (`MIT`) | Transitive | micromark/micromark-extension-gfm-tagfilter | `THIRD_PARTY_LICENSES/npm/micromark-extension-gfm-tagfilter-2.0.0-536804b3adbf.txt` | Verified |
| `micromark-extension-gfm-task-list-item` | 2.1.0 | MIT (`MIT`) | Transitive | micromark/micromark-extension-gfm-task-list-item | `THIRD_PARTY_LICENSES/npm/micromark-extension-gfm-task-list-item-2.1.0-536804b3adbf.txt` | Verified |
| `micromark-factory-destination` | 2.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-factory-destination) | `THIRD_PARTY_LICENSES/npm/micromark-factory-destination-2.0.1-dd1081884a92.txt` | Verified |
| `micromark-factory-label` | 2.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-factory-label) | `THIRD_PARTY_LICENSES/npm/micromark-factory-label-2.0.1-dd1081884a92.txt` | Verified |
| `micromark-factory-space` | 2.1.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-factory-space) | `THIRD_PARTY_LICENSES/npm/micromark-factory-space-2.1.0-dd1081884a92.txt` | Verified |
| `micromark-factory-title` | 2.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-factory-title) | `THIRD_PARTY_LICENSES/npm/micromark-factory-title-2.0.1-dd1081884a92.txt` | Verified |
| `micromark-factory-whitespace` | 2.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-factory-whitespace) | `THIRD_PARTY_LICENSES/npm/micromark-factory-whitespace-2.0.1-dd1081884a92.txt` | Verified |
| `micromark-util-character` | 2.1.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-util-character) | `THIRD_PARTY_LICENSES/npm/micromark-util-character-2.1.1-dd1081884a92.txt` | Verified |
| `micromark-util-chunked` | 2.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-util-chunked) | `THIRD_PARTY_LICENSES/npm/micromark-util-chunked-2.0.1-dd1081884a92.txt` | Verified |
| `micromark-util-classify-character` | 2.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-util-classify-character) | `THIRD_PARTY_LICENSES/npm/micromark-util-classify-character-2.0.1-dd1081884a92.txt` | Verified |
| `micromark-util-combine-extensions` | 2.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-util-combine-extensions) | `THIRD_PARTY_LICENSES/npm/micromark-util-combine-extensions-2.0.1-dd1081884a92.txt` | Verified |
| `micromark-util-decode-numeric-character-reference` | 2.0.2 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-util-decode-numeric-character-reference) | `THIRD_PARTY_LICENSES/npm/micromark-util-decode-numeric-character-reference-2.0.2-dd1081884a92.txt` | Verified |
| `micromark-util-decode-string` | 2.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-util-decode-string) | `THIRD_PARTY_LICENSES/npm/micromark-util-decode-string-2.0.1-dd1081884a92.txt` | Verified |
| `micromark-util-edit-map` | 1.0.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-util-edit-map) | `THIRD_PARTY_LICENSES/npm/micromark-util-edit-map-1.0.0-dd1081884a92.txt` | Verified |
| `micromark-util-encode` | 2.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-util-encode) | `THIRD_PARTY_LICENSES/npm/micromark-util-encode-2.0.1-dd1081884a92.txt` | Verified |
| `micromark-util-html-tag-name` | 2.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-util-html-tag-name) | `THIRD_PARTY_LICENSES/npm/micromark-util-html-tag-name-2.0.1-dd1081884a92.txt` | Verified |
| `micromark-util-normalize-identifier` | 2.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-util-normalize-identifier) | `THIRD_PARTY_LICENSES/npm/micromark-util-normalize-identifier-2.0.1-dd1081884a92.txt` | Verified |
| `micromark-util-resolve-all` | 2.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-util-resolve-all) | `THIRD_PARTY_LICENSES/npm/micromark-util-resolve-all-2.0.1-dd1081884a92.txt` | Verified |
| `micromark-util-sanitize-uri` | 2.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-util-sanitize-uri) | `THIRD_PARTY_LICENSES/npm/micromark-util-sanitize-uri-2.0.1-dd1081884a92.txt` | Verified |
| `micromark-util-subtokenize` | 2.1.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-util-subtokenize) | `THIRD_PARTY_LICENSES/npm/micromark-util-subtokenize-2.1.0-dd1081884a92.txt` | Verified |
| `micromark-util-symbol` | 2.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-util-symbol) | `THIRD_PARTY_LICENSES/npm/micromark-util-symbol-2.0.1-dd1081884a92.txt` | Verified |
| `micromark-util-types` | 2.0.3 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromark/micromark/tree/main/packages/micromark-util-types) | `THIRD_PARTY_LICENSES/npm/micromark-util-types-2.0.3-dd1081884a92.txt` | Verified |
| `mime-db` | 1.54.0 | MIT (`MIT`) | Transitive | jshttp/mime-db | `THIRD_PARTY_LICENSES/npm/mime-db-1.54.0-cc1dfd4dafa2.txt` | Verified |
| `mime-types` | 3.0.2 | MIT (`MIT`) | Transitive | jshttp/mime-types | `THIRD_PARTY_LICENSES/npm/mime-types-3.0.2-71f83c4c0621.txt` | Verified |
| `molstar` | 5.13.1 | MIT (`MIT`) | Runtime | [上游项目](https://github.com/molstar/molstar#readme) | `THIRD_PARTY_LICENSES/npm/molstar-5.13.1-aa42900c6ea7.txt` | Verified |
| `ms` | 2.1.3 | MIT (`MIT`) | Transitive | vercel/ms | `THIRD_PARTY_LICENSES/npm/ms-2.1.3-1662fae9b531.md` | Verified |
| `mutative` | 1.3.0 | MIT (`MIT`) | Transitive | [上游项目](https://mutative.js.org/) | `THIRD_PARTY_LICENSES/npm/mutative-1.3.0-8f0bab26b1ed.txt` | Verified |
| `nanoid` | 3.3.20 | MIT (`MIT`) | Transitive | ai/nanoid | `THIRD_PARTY_LICENSES/npm/nanoid-3.3.20-da4db1480d9b.txt` | Verified |
| `negotiator` | 0.6.4 | MIT (`MIT`) | Transitive | jshttp/negotiator | `THIRD_PARTY_LICENSES/npm/negotiator-0.6.4-553d4d20029a.txt` | Verified |
| `node-addon-api` | 7.1.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/nodejs/node-addon-api) | `THIRD_PARTY_LICENSES/npm/node-addon-api-7.1.1-89024017b88a.md` | Verified |
| `node-releases` | 2.0.66 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/chicoxyzzy/node-releases.git) | `THIRD_PARTY_LICENSES/npm/node-releases-2.0.66-3706296ed611.txt` | Verified |
| `object-assign` | 4.1.1 | MIT (`MIT`) | Transitive | sindresorhus/object-assign | `THIRD_PARTY_LICENSES/npm/object-assign-4.1.1-6fb9754611c2.txt` | Verified |
| `object-inspect` | 1.14.0 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/inspect-js/object-inspect) | `THIRD_PARTY_LICENSES/npm/object-inspect-1.14.0-bd40cc437e28.txt` | Verified |
| `on-finished` | 2.4.2 | MIT (`MIT`) | Transitive | jshttp/on-finished | `THIRD_PARTY_LICENSES/npm/on-finished-2.4.2-8089bcc08845.txt` | Verified |
| `on-headers` | 1.1.0 | MIT (`MIT`) | Transitive | jshttp/on-headers | `THIRD_PARTY_LICENSES/npm/on-headers-1.1.0-74d8054d56d5.txt` | Verified |
| `once` | 1.4.0 | ISC (`ISC`) | Transitive | git://github.com/isaacs/once | `THIRD_PARTY_LICENSES/npm/once-1.4.0-4ec3d4c66cd8.txt` | Verified |
| `parse-entities` | 4.0.2 | MIT (`MIT`) | Transitive | wooorm/parse-entities | `THIRD_PARTY_LICENSES/npm/parse-entities-4.0.2-5d0698266086.txt` | Verified |
| `@types/unist` | 2.0.11 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/unist) | `THIRD_PARTY_LICENSES/npm/@types-unist-2.0.11-c2cfccb812fe.txt` | Verified |
| `parseurl` | 1.3.3 | MIT (`MIT`) | Transitive | pillarjs/parseurl | `THIRD_PARTY_LICENSES/npm/parseurl-1.3.3-11d017c3b9f1.txt` | Verified |
| `path-to-regexp` | 8.4.2 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/pillarjs/path-to-regexp.git) | `THIRD_PARTY_LICENSES/npm/path-to-regexp-8.4.2-4eeb3271453a.txt` | Verified |
| `picocolors` | 1.1.1 | ISC (`ISC`) | Transitive | alexeyraspopov/picocolors | `THIRD_PARTY_LICENSES/npm/picocolors-1.1.1-6582629e2979.txt` | Verified |
| `picomatch` | 4.0.7 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/micromatch/picomatch) | `THIRD_PARTY_LICENSES/npm/picomatch-4.0.7-d0cd141b0c32.txt` | Verified |
| `playwright` | 1.58.2 | Apache-2.0 (`Apache-2.0`) | Transitive | [上游项目](https://playwright.dev) | `THIRD_PARTY_LICENSES/npm/playwright-1.58.2-45873d00a0dd.txt`, `THIRD_PARTY_LICENSES/npm/playwright-1.58.2-6d602191187b.txt` | Verified |
| `playwright-core` | 1.58.2 | Apache-2.0 (`Apache-2.0`) | Transitive | [上游项目](https://playwright.dev) | `THIRD_PARTY_LICENSES/npm/playwright-core-1.58.2-45873d00a0dd.txt`, `THIRD_PARTY_LICENSES/npm/playwright-core-1.58.2-6d602191187b.txt` | Verified |
| `postcss` | 8.5.34 | MIT (`MIT`) | Transitive | [上游项目](https://postcss.org/) | `THIRD_PARTY_LICENSES/npm/postcss-8.5.34-5be1f3465bba.txt` | Verified |
| `property-information` | 7.2.0 | MIT (`MIT`) | Transitive | wooorm/property-information | `THIRD_PARTY_LICENSES/npm/property-information-7.2.0-5d0698266086.txt` | Verified |
| `proxy-addr` | 2.0.8 | MIT (`MIT`) | Transitive | jshttp/proxy-addr | `THIRD_PARTY_LICENSES/npm/proxy-addr-2.0.8-a7996721249a.txt` | Verified |
| `qs` | 6.17.1 | BSD-3-Clause (`BSD-3-Clause`) | Transitive | [上游项目](https://github.com/ljharb/qs) | `THIRD_PARTY_LICENSES/npm/qs-6.17.1-e7dc37bf662d.md` | Verified |
| `range-parser` | 1.3.0 | MIT (`MIT`) | Transitive | jshttp/range-parser | `THIRD_PARTY_LICENSES/npm/range-parser-1.3.0-f655e6291356.txt` | Verified |
| `raw-body` | 3.0.2 | MIT (`MIT`) | Transitive | stream-utils/raw-body | `THIRD_PARTY_LICENSES/npm/raw-body-3.0.2-37876d7de8bd.txt` | Verified |
| `react` | 19.2.4 | MIT (`MIT`) | Runtime | [上游项目](https://react.dev/) | `THIRD_PARTY_LICENSES/npm/react-19.2.4-da6d3703ed11.txt` | Verified |
| `react-dom` | 19.2.4 | MIT (`MIT`) | Runtime | [上游项目](https://react.dev/) | `THIRD_PARTY_LICENSES/npm/react-dom-19.2.4-da6d3703ed11.txt` | Verified |
| `react-markdown` | 10.1.0 | MIT (`MIT`) | Transitive | remarkjs/react-markdown | `THIRD_PARTY_LICENSES/npm/react-markdown-10.1.0-f6196c64e144.txt` | Verified |
| `react-refresh` | 0.18.0 | MIT (`MIT`) | Transitive | [上游项目](https://react.dev/) | `THIRD_PARTY_LICENSES/npm/react-refresh-0.18.0-da6d3703ed11.txt` | Verified |
| `readdirp` | 4.1.2 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/paulmillr/readdirp) | `THIRD_PARTY_LICENSES/npm/readdirp-4.1.2-dffec71d93f2.txt` | Verified |
| `remark-gfm` | 4.0.1 | MIT (`MIT`) | Transitive | remarkjs/remark-gfm | `THIRD_PARTY_LICENSES/npm/remark-gfm-4.0.1-dd1081884a92.txt` | Verified |
| `remark-parse` | 11.0.0 | MIT (`MIT`) | Transitive | [上游项目](https://remark.js.org) | `THIRD_PARTY_LICENSES/npm/remark-parse-11.0.0-413654b0a78b.txt` | Verified |
| `remark-rehype` | 11.1.2 | MIT (`MIT`) | Transitive | remarkjs/remark-rehype | `THIRD_PARTY_LICENSES/npm/remark-rehype-11.1.2-dd1081884a92.txt` | Verified |
| `remark-stringify` | 11.0.0 | MIT (`MIT`) | Transitive | [上游项目](https://remark.js.org) | `THIRD_PARTY_LICENSES/npm/remark-stringify-11.0.0-413654b0a78b.txt` | Verified |
| `rollup` | 4.69.2 | MIT (`MIT`) | Transitive | [上游项目](https://rollupjs.org/) | `THIRD_PARTY_LICENSES/npm/rollup-4.69.2-7e17e6b772ee.md` | Verified |
| `router` | 2.3.0 | MIT (`MIT`) | Transitive | pillarjs/router | `THIRD_PARTY_LICENSES/npm/router-2.3.0-d0bca4e51715.txt` | Verified |
| `rxjs` | 7.8.2 | Apache-2.0 (`Apache-2.0`) | Transitive | [上游项目](https://rxjs.dev) | `THIRD_PARTY_LICENSES/npm/rxjs-7.8.2-81c407ac7178.txt` | Verified |
| `safe-buffer` | 5.2.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/feross/safe-buffer) | `THIRD_PARTY_LICENSES/npm/safe-buffer-5.2.1-c7cc929b5708.txt` | Verified |
| `safer-buffer` | 2.1.2 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/ChALkeR/safer-buffer) | `THIRD_PARTY_LICENSES/npm/safer-buffer-2.1.2-4bc935e71be1.txt` | Verified |
| `sass` | 1.97.3 | MIT (`MIT`) | Development | [上游项目](https://github.com/sass/dart-sass) | `THIRD_PARTY_LICENSES/npm/sass-1.97.3-02b41feb22ca.txt` | Verified |
| `scheduler` | 0.27.0 | MIT (`MIT`) | Transitive | [上游项目](https://react.dev/) | `THIRD_PARTY_LICENSES/npm/scheduler-0.27.0-da6d3703ed11.txt` | Verified |
| `semver` | 6.3.2 | ISC (`ISC`) | Transitive | [上游项目](https://github.com/npm/node-semver) | `THIRD_PARTY_LICENSES/npm/semver-6.3.2-4ec3d4c66cd8.txt` | Verified |
| `send` | 1.2.1 | MIT (`MIT`) | Transitive | pillarjs/send | `THIRD_PARTY_LICENSES/npm/send-1.2.1-25a328069fe7.txt` | Verified |
| `serve-static` | 2.2.1 | MIT (`MIT`) | Transitive | expressjs/serve-static | `THIRD_PARTY_LICENSES/npm/serve-static-2.2.1-63b9a188d7d4.txt` | Verified |
| `setprototypeof` | 1.2.0 | ISC (`ISC`) | Transitive | [上游项目](https://github.com/wesleytodd/setprototypeof) | `THIRD_PARTY_LICENSES/npm/setprototypeof-1.2.0-76d6d1ea0c26.txt` | Verified |
| `side-channel` | 1.1.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/ljharb/side-channel#readme) | `THIRD_PARTY_LICENSES/npm/side-channel-1.1.1-cfc3f455254c.txt` | Verified |
| `side-channel-list` | 1.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/ljharb/side-channel-list#readme) | `THIRD_PARTY_LICENSES/npm/side-channel-list-1.0.1-5e325595b4ea.txt` | Verified |
| `side-channel-map` | 1.0.1 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/ljharb/side-channel-map#readme) | `THIRD_PARTY_LICENSES/npm/side-channel-map-1.0.1-5e325595b4ea.txt` | Verified |
| `side-channel-weakmap` | 1.0.2 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/ljharb/side-channel-weakmap#readme) | `THIRD_PARTY_LICENSES/npm/side-channel-weakmap-1.0.2-cfc3f455254c.txt` | Verified |
| `source-map-js` | 1.3.0 | BSD-3-Clause (`BSD-3-Clause`) | Transitive | [上游项目](https://github.com/7rulnik/source-map-js) | `THIRD_PARTY_LICENSES/npm/source-map-js-1.3.0-6cb0631f71c7.txt` | Verified |
| `space-separated-tokens` | 2.0.2 | MIT (`MIT`) | Transitive | wooorm/space-separated-tokens | `THIRD_PARTY_LICENSES/npm/space-separated-tokens-2.0.2-ca4662cb5d1b.txt` | Verified |
| `statuses` | 2.0.2 | MIT (`MIT`) | Transitive | jshttp/statuses | `THIRD_PARTY_LICENSES/npm/statuses-2.0.2-512cfa4d5e7a.txt` | Verified |
| `stringify-entities` | 4.0.5 | MIT (`MIT`) | Transitive | wooorm/stringify-entities | `THIRD_PARTY_LICENSES/npm/stringify-entities-4.0.5-5d0698266086.txt` | Verified |
| `style-to-object` | 2.0.2 | MIT (`MIT`) | Transitive | [上游项目](https://github.com/remarkablemark/style-to-object) | `THIRD_PARTY_LICENSES/npm/style-to-object-2.0.2-896c9fd6b5fc.txt` | Verified |
| `swagger-ui-dist` | 5.36.0 | Apache-2.0 (`Apache-2.0`) | Transitive | git@github.com:swagger-api/swagger-ui.git | `THIRD_PARTY_LICENSES/npm/swagger-ui-dist-5.36.0-cfc7749b96f6.txt`, `THIRD_PARTY_LICENSES/npm/swagger-ui-dist-5.36.0-0d20d1adef18.txt` | Verified |
| `tinyglobby` | 0.2.17 | MIT (`MIT`) | Transitive | [上游项目](https://superchupu.dev/tinyglobby) | `THIRD_PARTY_LICENSES/npm/tinyglobby-0.2.17-22c68811e174.txt` | Verified |
| `toidentifier` | 1.0.1 | MIT (`MIT`) | Transitive | component/toidentifier | `THIRD_PARTY_LICENSES/npm/toidentifier-1.0.1-a832d679750e.txt` | Verified |
| `trim-lines` | 3.0.1 | MIT (`MIT`) | Transitive | wooorm/trim-lines | `THIRD_PARTY_LICENSES/npm/trim-lines-3.0.1-9f084fac69d8.txt` | Verified |
| `trough` | 2.2.0 | MIT (`MIT`) | Transitive | wooorm/trough | `THIRD_PARTY_LICENSES/npm/trough-2.2.0-6c03fd41cfd7.txt` | Verified |
| `tslib` | 2.9.1 | 0BSD (`0BSD`) | Transitive | [上游项目](https://www.typescriptlang.org/) | `THIRD_PARTY_LICENSES/npm/tslib-2.9.1-210b19e54313.txt` | Verified |
| `type-is` | 2.1.0 | MIT (`MIT`) | Transitive | jshttp/type-is | `THIRD_PARTY_LICENSES/npm/type-is-2.1.0-23d466b1b134.txt` | Verified |
| `typescript` | 5.9.3 | Apache-2.0 (`Apache-2.0`) | Development | [上游项目](https://www.typescriptlang.org/) | `THIRD_PARTY_LICENSES/npm/typescript-5.9.3-a7d00bfd5452.txt` | Verified |
| `undici-types` | 6.21.0 | MIT (`MIT`) | Transitive | [上游项目](https://undici.nodejs.org) | `THIRD_PARTY_LICENSES/npm/undici-types-6.21.0-a6db8096b270.txt` | Verified |
| `unified` | 11.0.5 | MIT (`MIT`) | Transitive | [上游项目](https://unifiedjs.com) | `THIRD_PARTY_LICENSES/npm/unified-11.0.5-05811400116e.txt` | Verified |
| `unist-util-is` | 6.0.1 | MIT (`MIT`) | Transitive | syntax-tree/unist-util-is | `THIRD_PARTY_LICENSES/npm/unist-util-is-6.0.1-82974dbf2639.txt` | Verified |
| `unist-util-position` | 5.0.0 | MIT (`MIT`) | Transitive | syntax-tree/unist-util-position | `THIRD_PARTY_LICENSES/npm/unist-util-position-5.0.0-63cb98b3f6ab.txt` | Verified |
| `unist-util-stringify-position` | 4.0.0 | MIT (`MIT`) | Transitive | syntax-tree/unist-util-stringify-position | `THIRD_PARTY_LICENSES/npm/unist-util-stringify-position-4.0.0-ca4662cb5d1b.txt` | Verified |
| `unist-util-visit` | 5.2.0 | MIT (`MIT`) | Transitive | syntax-tree/unist-util-visit | `THIRD_PARTY_LICENSES/npm/unist-util-visit-5.2.0-dd1081884a92.txt` | Verified |
| `unist-util-visit-parents` | 6.1.0 | MIT (`MIT`) | Transitive | syntax-tree/unist-util-visit-parents | `THIRD_PARTY_LICENSES/npm/unist-util-visit-parents-6.1.0-dd1081884a92.txt` | Verified |
| `unpipe` | 1.0.0 | MIT (`MIT`) | Transitive | stream-utils/unpipe | `THIRD_PARTY_LICENSES/npm/unpipe-1.0.0-1a526fbe8d85.txt` | Verified |
| `update-browserslist-db` | 1.4.0 | MIT (`MIT`) | Transitive | browserslist/update-db | `THIRD_PARTY_LICENSES/npm/update-browserslist-db-1.4.0-9877e90da14a.txt` | Verified |
| `vary` | 1.1.2 | MIT (`MIT`) | Transitive | jshttp/vary | `THIRD_PARTY_LICENSES/npm/vary-1.1.2-bd47ce7b88c7.txt` | Verified |
| `vfile` | 6.0.3 | MIT (`MIT`) | Transitive | vfile/vfile | `THIRD_PARTY_LICENSES/npm/vfile-6.0.3-05811400116e.txt` | Verified |
| `vfile-message` | 4.0.4 | MIT (`MIT`) | Transitive | vfile/vfile-message | `THIRD_PARTY_LICENSES/npm/vfile-message-4.0.4-dd1081884a92.txt` | Verified |
| `vite` | 7.3.1 | MIT (`MIT`) | Development | [上游项目](https://vite.dev) | `THIRD_PARTY_LICENSES/npm/vite-7.3.1-2ef0b8a67599.md` | Verified |
| `wrappy` | 1.0.2 | ISC (`ISC`) | Transitive | [上游项目](https://github.com/npm/wrappy) | `THIRD_PARTY_LICENSES/npm/wrappy-1.0.2-4ec3d4c66cd8.txt` | Verified |
| `yallist` | 3.1.1 | ISC (`ISC`) | Transitive | [上游项目](https://github.com/isaacs/yallist) | `THIRD_PARTY_LICENSES/npm/yallist-3.1.1-4ec3d4c66cd8.txt` | Verified |
| `zwitch` | 2.0.4 | MIT (`MIT`) | Transitive | wooorm/zwitch | `THIRD_PARTY_LICENSES/npm/zwitch-2.0.4-ca4662cb5d1b.txt` | Verified |

## Mol* 与生产前端 bundle

`molstar` 5.13.1 的 npm 发行包许可证为 MIT，随其发行目录中的许可证文本一并收录。Mol* 的依赖树仍按每个第三方包的自身许可处理，不能仅凭 Mol* 的 MIT 标记覆盖传递依赖。

`caniuse-lite` 1.0.30001829 提供浏览器兼容数据，发行包 LICENSE 为 Creative Commons Attribution 4.0 International（CC BY 4.0），上游说明可通过注明数据来源为 `caniuse.com` 满足来源归属。Cas9Scope 未修改该数据，并随包保留完整 LICENSE。该依赖属于前端构建/开发依赖；Phase 6.2.6-C 在新解压 npm 安装树中未发现 caniuse-lite 模块或数据进入正式浏览器 JavaScript/source map。许可证全文路径见上表。

## Biopython 许可条件

Biopython 1.88 的发行级默认许可为自定义 Biopython License Agreement，非 SPDX 标准许可证。许可文本允许任何用途的使用、复制、修改和分发且不收费，但要求在副本及支持文档中保留版权和许可声明；未经特定许可，不得将贡献者或版权持有人的姓名用于广告或宣传。文本同时声明担保和责任限制。

Cas9Scope 运行代码导入 `Bio.__version__`、`Bio.Align.PairwiseAligner`；测试导入 `Bio.PDB.MMCIF2Dict`。Biopython 1.88 对应实际模块文件头均明确允许选择 Biopython License Agreement 或 BSD 3-Clause。本项目对这些使用到的双许可模块记录为选择 BSD-3-Clause；同时保留该发行包完整 LICENSE.rst（其中同时包含两份许可文本），不将整个 Biopython 发行包宣称为 BSD 或 SPDX 标准许可。条件和模块证据详见内部 `BIOPYTHON_LICENSE_SCOPE_REVIEW.md` 与依赖清单。

## 科学结构数据与其他材料

RCSB/wwPDB 官方政策说明 PDB archive data files 适用 CC0 1.0。Cas9Scope 在 [数据溯源](docs/DATA_PROVENANCE.md) 中保留 1JWC、7S4U、7S4V、7S4X、5F9R 条目、作者和论文归属。该 CC0 政策不覆盖论文全文、论文图片、网页文章、第三方插图或非 PDB archive 数据。官方政策：[RCSB PDB Usage Policies](https://www.rcsb.org/pages/policies)，[wwPDB usage policy](https://www.wwpdb.org/about/usage-policy)（查阅日期 2026-12-07）。

维护者已确认有权授权的 Cas9Scope 项目原创科学计算结果、人工注释、映射和整理成果采用 CC BY 4.0，具体范围见 `docs/PROJECT_DATA_LICENSE.md`。该许可仅适用于项目原创部分，不扩展到第三方材料。PDB archive 坐标/登记字段仍在 CC0 1.0 边界内；论文表格按其论文许可和署名条件处理。

Bravo et al. 2022 Extended Data Table 1 中的序列行按该文章 CC BY 4.0 处理，署名应注明作者、题名、DOI、许可链接，并说明本项目做过序列格式规范化、字段映射或其他更改。Source 列中的 IDT/Synthego 是论文记录的合成来源，不视为供应商另行授权，也不扩展到供应商目录或其他材料。文章许可声明约定 third-party materials 若被 credit line 排除则不在许可内；此表没有检出单独排除标记，随发布材料保留该检查依据。

5F9R 仅按 RCSB PDB deposited entity/polymer/coordinate 数据和必要书目事实呈现；本项目没有核验 Jiang et al. 2016 实验合成 oligo 的精确序列。不得把 5F9R 的 PDB 登记序列称作已验证的 Jiang 实验 oligo。

## 许可证文本与 NOTICE 索引

`THIRD_PARTY_LICENSES/python/` 与 `THIRD_PARTY_LICENSES/npm/` 中的文件来自对应安装发行目录；SHA-256 和发行包内相对路径记录在本次内部审计清单中。Apache-2.0 包若上游发行目录提供 NOTICE，则对应 NOTICE 原文随包收录。Python `packaging` 26.4 按本候选发行方选用 Apache-2.0（其发行包提供 Apache-2.0 OR BSD-2-Clause，并同时随包保留两份原文）。对于没有许可证文本、上游特别许可条款或依赖 bundle 归属尚未核实的条目，本候选仍保留审查状态，不以本表取代上游条款或法律意见。

## Phase 6.2.6-C：项目原创科学数据范围

维护者于 2026-12-08 确认，有权授权项目原创科学计算结果、人工注释、映射和整理成果公开发行。该决定不覆盖 PDB 以外第三方材料。维护者已正式确认项目原创科学数据采用 CC BY 4.0；许可文本和字段边界见 `docs/PROJECT_DATA_LICENSE.md` 与 `docs/DATA_PROVENANCE.md`。

五项运行文件是混合来源容器，不作为一个整体套用单一许可：PDB ID、链/残基编号、登记序列、component 与坐标字段按 RCSB PDB archive CC0 1.0 归属；Bravo 2022 Extended Data Table 1 序列按文章 CC BY 4.0 并提供适当署名及规范化修改说明；项目角色分类、映射结果、覆盖统计、方向/置信度、来源核验状态、解释性注释和生成时间等原创计算/整理字段按项目数据 CC BY 4.0 授权。Jiang 2016 条目只含书目事实、PDB deposited 信息及“未恢复精确实验 oligo”的项目状态，不作为实验合成序列来源。字段清单见 `docs/DATA_PROVENANCE.md` 和内部字段矩阵。



## 来源材料的推荐署名格式

- **Bravo 2022 论文表格序列（经本项目规范化）**：Bravo JPK et al., “Structural basis for mismatch surveillance by CRISPR–Cas9,” *Nature* 603 (2022): 343–347, DOI: <https://doi.org/10.1038/s41586-022-04470-1>, article licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Cas9Scope 转录并进行了碱基大小写/空格/修饰标签规范化及字段映射；长度差异按记录保留，未对源记录做静默纠正。PMC 文章的许可声明和第三方 credit-line 例外见 <https://pmc.ncbi.nlm.nih.gov/articles/PMC8907077/>。
- **RCSB/wwPDB archive data files**：对应 PDB ID 与沉积作者/原论文按 [RCSB PDB usage policies](https://www.rcsb.org/pages/policies) 归属；archive data files 适用 CC0 1.0。该 CC0 说明不覆盖论文全文、非 archive 图像或其他第三方网页材料。
