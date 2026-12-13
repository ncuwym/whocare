// FR-05：代码高亮与目录交互的入口，待接入 highlight.js。
document.addEventListener('DOMContentLoaded', function () {
  const tocLinks = document.querySelectorAll('.toc a');
  tocLinks.forEach(function (link) {
    link.addEventListener('click', function () {
      tocLinks.forEach(function (item) { item.classList.remove('active'); });
      link.classList.add('active');
    });
  });
});
