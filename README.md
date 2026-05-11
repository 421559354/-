# BWiki 角色语音下载工具

这是一个用于从 BWiki 页面下载指定游戏角色语音的 Python 脚本。

当前脚本默认适配：

- 游戏：崩坏：星穹铁道 BWiki
- 页面地址：https://wiki.biligame.com/sr/
- 下载内容：指定角色「语音」页面中的 `.mp3` 音频文件
- 保存位置：`voices/角色名/`

例如，当前代码会下载：

```python
CHARACTER_NAME = "赛飞儿"