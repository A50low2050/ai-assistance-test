"""HTML-фикстуры для тестов парсера."""

PRODUCT_HTML: str = """\
<html>
  <body>
    <h1 id="pagetitle">Стойкая крем-краска Farmavita Life Color Plus 1.0 чёрный 100 мл</h1>
    <div class="article iblock" itemprop="additionalProperty" itemscope>
      <span class="block_title" itemprop="name">Артикул:</span>
      <span class="value" itemprop="value">1010</span>
    </div>
    <div class="preview_text dotdot">Краткое описание товара.</div>
    <div class="price_matrix_block blocked_for_order">
      <div class="price" data-currency="RUB" data-value="670">
        <span class="values_wrapper">
          <span class="price_value">670</span>
          <span class="price_currency"> руб.</span>
        </span>
      </div>
      <span class="register-for-price">Узнать цену</span>
    </div>
    <div class="item-stock">
      <span class="value"><span class="store_view">3 шт.</span></span>
    </div>
    <div class="tabs_section">
      <div class="col-md-6">
        <h4>Описание</h4>
        Перманентный краситель с низким содержанием аммиака.<br />
        <br />
        Интенсивное восстановление волос.
      </div>
      <div class="col-md-6">
        <h4>Характеристики</h4>
        <div class="char_block">
          <table class="props_list">
            <tr>
              <td class="char_name"><span itemprop="name">Объем</span></td>
              <td class="char_value"><span itemprop="value">100 мл</span></td>
            </tr>
            <tr>
              <td class="char_name"><span itemprop="name">Цвет</span></td>
              <td class="char_value"><span itemprop="value">черный</span></td>
            </tr>
          </table>
        </div>
      </div>
    </div>
  </body>
</html>
"""

PRODUCT_NO_PRICE_HTML: str = """\
<html>
  <body>
    <h1 id="pagetitle">Профессиональная краска по запросу</h1>
    <div class="price_matrix_block blocked_for_order">
      <span class="register-for-price">Узнать цену</span>
    </div>
    <div class="item-stock">
      <span class="value"><span class="store_view">Много</span></span>
    </div>
  </body>
</html>
"""

CATALOG_PAGE_1_HTML: str = """\
<html>
  <body>
    <div class="catalog_item main_item_wrapper item_wrap" id="bx_1">
      <div class="item-title">
        <a href="/catalog/dlya_volos/kraska_dlya_volos/prod_1/" class="dark_link">
          <span>Товар 1</span>
        </a>
      </div>
    </div>
    <div class="catalog_item main_item_wrapper item_wrap" id="bx_2">
      <div class="item-title">
        <a href="/catalog/dlya_volos/kraska_dlya_volos/prod_2/" class="dark_link">
          <span>Товар 2</span>
        </a>
      </div>
    </div>
    <div class="module-pagination">
      <a href="/catalog/dlya_volos/kraska_dlya_volos/" class="dark_link">1</a>
      <a href="/catalog/dlya_volos/kraska_dlya_volos/?PAGEN_1=2" class="dark_link">2</a>
    </div>
  </body>
</html>
"""

CATALOG_PAGE_2_HTML: str = """\
<html>
  <body>
    <div class="catalog_item main_item_wrapper item_wrap" id="bx_3">
      <div class="item-title">
        <a href="/catalog/dlya_volos/kraska_dlya_volos/prod_3/" class="dark_link">
          <span>Товар 3</span>
        </a>
      </div>
    </div>
  </body>
</html>
"""

EMPTY_CATALOG_HTML: str = """\
<html>
  <body></body>
</html>
"""
