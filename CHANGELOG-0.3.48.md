# ComicBox v0.3.48

## Reader 左侧漫画列表间距优化

- 将 Reader 左侧漫画列表从 QListWidget IconMode 改为 ListMode + 自定义卡片 Widget。
- 封面固定为 120 × 180 px（2:3），完整显示、不裁切。
- 漫画名称置于封面下方，单行居中，超长自动省略。
- 卡片高度收紧至 210 px，减少原 IconMode 网格产生的大块空白。
- 保留当前漫画选中高亮、点击切换和方向键切换。
