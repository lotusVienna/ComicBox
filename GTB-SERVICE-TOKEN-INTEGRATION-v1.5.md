# ComicBox Server GTB Integration v1.5

## UI changes
- Removed the duplicated online-gallery intro card from the page body.
- Kept the "在线画廊导入" tab and changed its 2-second hover tooltip into a compact rich card matching the former intro content: title, description, feature tags, and live engine connection state.
- Replaced the initial "正在读取导入服务状态…" placeholder in the add-task panel with actionable helper text. Actual API failures still show an error message.
- Improved GTB modal input styling (padding, focus ring, hover state) and made the three actions equal-sized at 112 × 38 px.

## Task status wording
- Removed the generic "等待处理" fallback for jobs whose `message` field is absent.
- Running/waiting/queued/paused/done/error jobs now get status-specific fallback descriptions.
- A running task without a GTB-provided phase message is described as "GTB 正在执行下载任务。"; this does not invent a more specific download phase.

## Important implementation detail
- Since the intro card was removed, its old `gallery-service-status` DOM element no longer exists. Polling now updates that element only when present and separately tracks connection state, preventing a null-element exception from making a healthy GTB connection appear unavailable.

## Validation
- Pytest: 50 passed.
- Node JavaScript syntax check: passed.
- ZIP integrity: passed.
- Docker build and live iStoreOS/GTB integration were not run in this environment.
- Two existing FastAPI `on_event` deprecation warnings remain.
