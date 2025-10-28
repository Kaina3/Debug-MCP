# Debug-MCP: Model Context Protocol を通じた Python デバッグ

AI アシスタントや開発ツールとの統合を目的とした、クリーンな API と CLI を通じてブレークポイントベースのデバッグ機能を提供する Python デバッグツールです。

[English](README.md) | 日本語

## 機能

- **ブレークポイントデバッグ**: 実行時にブレークポイントを設定してローカル変数を検査
- **セッション管理**: タイムアウト保護機能付きの分離されたデバッグセッション
- **デュアルインターフェース**: 
  - **CLI**: 美しいテーブル出力を備えたインタラクティブデバッグ (NEW!)
  - **API**: LLM/MCP 統合用の REST 風インターフェース
- **安全な実行**: 設定可能な制限付きサンドボックス化サブプロセス実行
- **型安全性**: リクエスト/レスポンス検証のための Pydantic v2 スキーマ
- **包括的なテスト**: ユニットテストと統合テストをカバーする 134 のテスト

## クイックスタート

### インストール

```bash
# リポジトリをクローン
git clone https://github.com/your-org/Debug-MCP.git
cd Debug-MCP

# 仮想環境を作成
uv venv

# CLI サポート付きでインストール
uv pip install -e ".[cli]"
```

### VS Code Copilot での使用

VS Code の GitHub Copilot でこのツールを使用するには、MCP サーバーを設定します。

**詳細な設定手順は [VS Code セットアップガイド](docs/vscode-setup.md) を参照してください。**

**クイック設定（Debug-MCPリポジトリから使用する場合）:**

1. MCP 設定ディレクトリを作成（macOS/Linux）:
   ```bash
   mkdir -p ~/Library/Application\ Support/Code/User/globalStorage/github.copilot-chat
   ```

2. `mcp.json` ファイルを編集:
   ```json
   {
     "mcpServers": {
       "python-debug": {
         "command": "uv",
         "args": ["run", "mcp-debug-server", "--workspace", "${workspaceFolder}"],
         "env": {"PYTHONUNBUFFERED": "1"}
       }
     }
   }
   ```

3. VS Code を再起動

**別のリポジトリから使用する場合:**

別のリポジトリからこのツールを使用する場合は、Debug-MCPのインストールパスを指定します:

```json
{
  "mcpServers": {
    "python-debug": {
      "command": "uv",
      "args": [
        "--directory",
        "/absolute/path/to/Debug-MCP",
        "run",
        "mcp-debug-server",
        "--workspace",
        "${workspaceFolder}"
      ],
      "env": {
        "PYTHONUNBUFFERED": "1"
      }
    }
  }
}
```

`/absolute/path/to/Debug-MCP` を実際のDebug-MCPインストールパスに置き換えてください。

**Copilot Chat での使用:**

```
@workspace src/main.py の 42 行目にブレークポイントを設定して、
そこでのローカル変数を確認してください。
```

設定例ファイルは `mcp-config-example.json` を参照してください。

### CLI の使用方法（インタラクティブデバッグに推奨）

```bash
# デバッグセッションを開始
SESSION_ID=$(uv run mcp-debug start-session src/app.py | jq -r .sessionId)

# ブレークポイントまで実行してローカル変数を検査
uv run mcp-debug run-to-breakpoint $SESSION_ID src/app.py 42 --format table

# 次のブレークポイントまで続行
uv run mcp-debug continue $SESSION_ID src/app.py 100 --format table

# セッションの状態を確認
uv run mcp-debug state $SESSION_ID --format table

# セッションを終了
uv run mcp-debug end $SESSION_ID
```

より多くの CLI の例については、[クイックスタートガイド](specs/001-python-debug-tool/quickstart.md)を参照してください。

### API の使用方法（Python 統合）

```python
from pathlib import Path
from mcp_debug_tool.sessions import SessionManager
from mcp_debug_tool.schemas import StartSessionRequest, BreakpointRequest

# 初期化
workspace = Path.cwd()
manager = SessionManager(workspace)

# セッションを作成
req = StartSessionRequest(entry="src/main.py", args=["--verbose"])
session = manager.create_session(req)

# ブレークポイントまで実行
bp_req = BreakpointRequest(file="src/main.py", line=15)
result = manager.run_to_breakpoint(session.sessionId, bp_req)

if result.hit:
    print(f"停止位置: {result.frameInfo.file}:{result.frameInfo.line}")
    print(f"ローカル変数: {result.locals}")

# 実行を継続
continue_result = manager.continue_execution(
    session.sessionId, 
    BreakpointRequest(file="src/main.py", line=42)
)

# クリーンアップ
manager.end_session(session.sessionId)
```

## 安全性と制約

### 実行制限

- **タイムアウト**: ブレークポイント操作ごとに 20 秒（設定可能）
- **出力キャプチャ**: セッションあたり最大 10MB
- **変数の深さ**: ローカル変数検査で最大 2 レベルのネスト
- **コレクションサイズ**: リスト/辞書で表示される最大 50 項目
- **文字列長**: 切り捨て前の最大 256 文字

### セキュリティ

- **パス検証**: プロジェクト相対パスのみ許可（`..` による移動不可）
- **サブプロセス分離**: デバッグ対象は分離されたサブプロセスで実行
- **作業ディレクトリ**: ワークスペースルートに固定
- **ネットワークなし**: デバッグ対象には特別なネットワークアクセスなし（ただしアプリケーションコードはネットワークを使用可能）

⚠️ **重要**: デバッガーは最小限の制限でユーザーコードを実行します。信頼できるコードのみをデバッグしてください。

## 開発

### セットアップ

詳細なセットアップ手順については、[docs/development.md](docs/development.md) を参照してください。

クイックコマンド:
```bash
# すべてのテストを実行（134 テスト）
uv run pytest

# カバレッジ付きでテストを実行
uv run pytest --cov=src/mcp_debug_tool --cov-report=html

# リント
uv run ruff check .

# フォーマット
uv run ruff format .

# リントの問題を自動修正
uv run ruff check --fix .
```

### プロジェクト構造

```
Debug-MCP/
├── src/
│   ├── mcp_debug_tool/      # コアデバッグエンジン
│   │   ├── server.py        # MCP サーバー（計画中）
│   │   ├── sessions.py      # セッション管理
│   │   ├── debugger.py      # bdb ベースのデバッガー
│   │   ├── runner.py        # サブプロセスランナー
│   │   ├── schemas.py       # Pydantic モデル
│   │   └── utils.py         # 変数表現ヘルパー
│   └── cli/
│       └── main.py          # Typer CLI
├── tests/
│   ├── unit/                # ユニットテスト（デバッガー、スキーマ、セッション）
│   └── integration/         # 統合テスト（エンドツーエンドワークフロー）
├── specs/
│   └── 001-python-debug-tool/  # 仕様書
└── docs/                    # 追加ドキュメント
```

## ドキュメント

- [VS Code セットアップガイド](docs/vscode-setup.md) - VS Code Copilot での MCP ツール使用方法 ⭐
- [クイックスタートガイド](specs/001-python-debug-tool/quickstart.md) - CLI と API の使用例
- [仕様書](specs/001-python-debug-tool/spec.md) - 完全な機能仕様
- [データモデル](specs/001-python-debug-tool/data-model.md) - エンティティスキーマと検証ルール
- [リサーチ](specs/001-python-debug-tool/research.md) - 設計決定と根拠
- [開発ガイド](docs/development.md) - セットアップと貢献ガイド
- [パフォーマンスチューニング](docs/performance-tuning.md) - タイムアウトとリソース設定
- [ロードマップ](docs/roadmap.md) - v2 の計画機能

## 現在の状況

すべての Phase 1-5 タスクが完了！最終仕上げフェーズが進行中です。

- ✅ Phase 1: 基盤（完了 - 6/6 テスト合格）
- ✅ Phase 2: コアロジック（完了 - 28/28 テスト合格）
- ✅ Phase 3: セッションライフサイクル（完了 - 29/29 テスト合格）
- ✅ Phase 4: ブレークポイント操作（完了 - 41/41 テスト合格）
- ✅ Phase 5: エラー可視性（完了 - 71/71 テスト合格）
- 🚧 最終フェーズ: 仕上げとドキュメント（進行中 - CLI 完了）

**合計: 134/134 テスト合格（100%）**

## 制限事項（v1）

- **行ブレークポイントのみ**: 条件付きブレークポイントや式はサポートされていません
- **スクリプトエントリのみ**: モジュール（`python -m`）や pytest ターゲットのサポートはありません
- **ステップ実行なし**: ブレークポイントまでの実行と続行操作のみ
- **シングルスレッド**: マルチスレッドデバッグのサポートなし

v2 で計画されている機能強化については、[docs/roadmap.md](docs/roadmap.md) を参照してください。

## 貢献

1. リポジトリをフォーク
2. 機能ブランチを作成（`git checkout -b feature/amazing-feature`）
3. テスト付きで変更を加える
4. テストとリントを実行（`uv run pytest && uv run ruff check .`）
5. 変更をコミット（`git commit -m 'Add amazing feature'`）
6. ブランチにプッシュ（`git push origin feature/amazing-feature`）
7. プルリクエストを開く

## ライセンス

[ここにライセンスを追加]

## 謝辞

以下を使用して構築:
- [bdb/pdb](https://docs.python.org/3/library/bdb.html) - Python の標準デバッガーフレームワーク
- [Pydantic](https://docs.pydantic.dev/) - Python 型アノテーションを使用したデータ検証
- [Typer](https://typer.tiangolo.com/) - Click をベースにした CLI フレームワーク
- [Rich](https://rich.readthedocs.io/) - 美しいターミナルフォーマット
- [pytest](https://pytest.org/) - テストフレームワーク
