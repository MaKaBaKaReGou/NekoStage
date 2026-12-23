// NekoStage 官方插件开发示例
// 所有本地插件均可通过 window.NekoStagePluginAPI 挂载钩子与快捷按钮
(function () {
  const api = window.NekoStagePluginAPI;
  if (!api) return;

  api.registerPlugin({
    id: 'hello-nekostage',
    name: '示例插件 · 舞台问候与统计',
    onInit() {
      // 在舞台菜单「扩展插件」区域注册一个快捷按钮
      api.registerQuickButton({
        pluginId: 'hello-nekostage',
        id: 'hello-stats',
        label: '✨ 舞台状态速览',
        onClick() {
          const snap = api.getStateSnapshot();
          api.showToast(
            `当前角色「${snap.charName}」· 好感度 ${snap.bondScore} · 已记录 ${snap.messageCount} 条剧情`
          );
        },
      });
    },
    // 可选钩子：在组装系统提示词后追加自定义设定段落
    onBeforePrompt(ctx) {
      // 返回字符串则会追加到系统提示词末尾；返回空串表示不修改
      return '';
    },
    // 可选钩子：玩家发送消息时触发
    onMessageSend(ctx) {
      // ctx: { text, charName }
    },
    // 可选钩子：AI 回复完成后触发
    onAfterReply(ctx) {
      // ctx: { text, emotion, charName, bondScore }
    },
  });
})();
