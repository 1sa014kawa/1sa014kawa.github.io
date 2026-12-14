// Keep section links clear of the header, including when navigation wraps.
const siteHeader = document.querySelector('.site-header');

if (siteHeader) {
  const updateHeaderHeight = () => {
    document.documentElement.style.setProperty(
      '--site-header-height', `${Math.ceil(siteHeader.getBoundingClientRect().height)}px`
    );
  };

  updateHeaderHeight();
  new ResizeObserver(updateHeaderHeight).observe(siteHeader);
}
