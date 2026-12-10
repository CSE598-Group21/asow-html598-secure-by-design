var count = 0;
ui.on("add", "click", function () {
  count += 1;
  ui.setText("value", String(count));
});
