from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from catalog.config import get_settings
from catalog.db.models import Category, Product, ProductImage
from catalog.db.session import Database


@dataclass(frozen=True)
class SeedResult:
    categories_inserted: int
    products_inserted: int
    images_inserted: int = 0


INITIAL_CATEGORIES: tuple[dict[str, str], ...] = (
    {
        "name": "Computadores",
        "slug": "computadores",
        "description": "Equipamentos e estações de trabalho para desenvolvimento e engenharia.",
    },
    {
        "name": "Periféricos",
        "slug": "perifericos",
        "description": "Teclados, mouses, monitores e acessórios ergonômicos.",
    },
    {
        "name": "Áudio e Vídeo",
        "slug": "audio-e-video",
        "description": "Headsets, microfones e webcams para reuniões e gravação.",
    },
    {
        "name": "Armazenamento e Rede",
        "slug": "armazenamento-e-rede",
        "description": "SSDs NVMe, hubs USB-C e switches para bancada local.",
    },
)

INITIAL_PRODUCTS: tuple[dict[str, object], ...] = (
    {
        "category_slug": "computadores",
        "name": "Notebook Dev 14",
        "slug": "notebook-dev-14",
        "description": "Notebook compacto com 32 GB de memória, SSD NVMe 1 TB e tela fosca.",
        "price_cents": 649900,
        "stock_quantity": 8,
        "active": True,
    },
    {
        "category_slug": "computadores",
        "name": "Workstation Compacta Linux",
        "slug": "workstation-compacta-linux",
        "description": "Mini PC silencioso com 12 núcleos e suporte a três monitores 4K.",
        "price_cents": 529900,
        "stock_quantity": 5,
        "active": True,
    },
    {
        "category_slug": "computadores",
        "name": "Ultrabook Cloud 13",
        "slug": "ultrabook-cloud-13",
        "description": "Chassi de alumínio ultraleve com bateria de longa duração e USB4.",
        "price_cents": 789900,
        "stock_quantity": 3,
        "active": True,
    },
    {
        "category_slug": "computadores",
        "name": "Mini Servidor Lab 64GB",
        "slug": "mini-servidor-lab-64gb",
        "description": "Servidor compacto ideal para containers, clusters locais e virtualização.",
        "price_cents": 899900,
        "stock_quantity": 0,
        "active": True,
    },
    {
        "category_slug": "perifericos",
        "name": "Teclado Mecânico Compacto",
        "slug": "teclado-mecanico-compacto",
        "description": "Teclado mecânico ABNT2 75% com switches táteis e cabo USB-C removível.",
        "price_cents": 42900,
        "stock_quantity": 25,
        "active": True,
    },
    {
        "category_slug": "perifericos",
        "name": "Monitor IPS 27",
        "slug": "monitor-ips-27",
        "description": "Monitor QHD de 27 polegadas com ajuste de altura e hub USB integrado.",
        "price_cents": 189900,
        "stock_quantity": 12,
        "active": True,
    },
    {
        "category_slug": "perifericos",
        "name": "Mouse Ergonômico Vertical",
        "slug": "mouse-ergonomico-vertical",
        "description": "Mouse sem fio com ângulo de 57 graus para conforto em longas jornadas.",
        "price_cents": 27990,
        "stock_quantity": 19,
        "active": True,
    },
    {
        "category_slug": "perifericos",
        "name": "Suporte Articulado para Monitor",
        "slug": "suporte-articulado-monitor",
        "description": "Braço a gás com padrão VESA 75/100 e organizador interno de cabos.",
        "price_cents": 21900,
        "stock_quantity": 30,
        "active": True,
    },
    {
        "category_slug": "perifericos",
        "name": "Deskpad Antiderrapante Grande",
        "slug": "deskpad-antiderrapante-grande",
        "description": "Tapete de mesa 90x40 cm com costura reforçada e superfície lisa.",
        "price_cents": 11990,
        "stock_quantity": 40,
        "active": True,
    },
    {
        "category_slug": "audio-e-video",
        "name": "Headset ANC Profissional",
        "slug": "headset-anc-profissional",
        "description": "Cancelamento ativo de ruído com microfone direcional para chamadas.",
        "price_cents": 89900,
        "stock_quantity": 14,
        "active": True,
    },
    {
        "category_slug": "audio-e-video",
        "name": "Webcam Full HD 60fps",
        "slug": "webcam-full-hd-60fps",
        "description": "Lente de vidro com correção automática de luz e tampa de privacidade.",
        "price_cents": 38900,
        "stock_quantity": 17,
        "active": True,
    },
    {
        "category_slug": "audio-e-video",
        "name": "Microfone Condensador USB-C",
        "slug": "microfone-condensador-usbc",
        "description": "Padrão cardioide com monitoramento sem latência e botão mute físico.",
        "price_cents": 54900,
        "stock_quantity": 9,
        "active": True,
    },
    {
        "category_slug": "armazenamento-e-rede",
        "name": "SSD NVMe 2TB PCIe 4.0",
        "slug": "ssd-nvme-2tb-pcie4",
        "description": "Leitura de até 7.000 MB/s com dissipador de baixo perfil para notebooks.",
        "price_cents": 94900,
        "stock_quantity": 11,
        "active": True,
    },
    {
        "category_slug": "armazenamento-e-rede",
        "name": "Dock USB-C 11 em 1",
        "slug": "dock-usbc-11-em-1",
        "description": "Saída HDMI 4K, Ethernet Gigabit, leitor SD e Power Delivery de 100 W.",
        "price_cents": 34900,
        "stock_quantity": 22,
        "active": True,
    },
    {
        "category_slug": "armazenamento-e-rede",
        "name": "Switch Gigabit 8 Portas",
        "slug": "switch-gigabit-8-portas",
        "description": "Carcaça metálica sem ventoinha para bancadas de teste e escritório.",
        "price_cents": 22900,
        "stock_quantity": 16,
        "active": True,
    },
    {
        "category_slug": "computadores",
        "name": "Protótipo Legado Descontinuado",
        "slug": "prototipo-legado-descontinuado",
        "description": "Item arquivado fora do catálogo público.",
        "price_cents": 199900,
        "stock_quantity": 1,
        "active": False,
    },
)

INITIAL_PRODUCT_IMAGES: tuple[dict[str, object], ...] = (
    {
        "product_slug": "notebook-dev-14",
        "storage_key": "static/images/products/notebook-dev-14.svg",
        "alt_text": "Notebook Dev 14 aberto em vista frontal",
        "position": 0,
        "is_primary": True,
    },
    {
        "product_slug": "notebook-dev-14",
        "storage_key": "static/images/products/notebook-dev-14-ports.svg",
        "alt_text": "Detalhe das conexões USB-C e HDMI do Notebook Dev 14",
        "position": 1,
        "is_primary": False,
    },
    {
        "product_slug": "workstation-compacta-linux",
        "storage_key": "static/images/products/workstation-compacta.svg",
        "alt_text": "Workstation Compacta Linux em chassi compacto",
        "position": 0,
        "is_primary": True,
    },
    {
        "product_slug": "ultrabook-cloud-13",
        "storage_key": "static/images/products/notebook-dev-14.svg",
        "alt_text": "Ultrabook Cloud 13 em perfil fino",
        "position": 0,
        "is_primary": True,
    },
    {
        "product_slug": "mini-servidor-lab-64gb",
        "storage_key": "static/images/products/workstation-compacta.svg",
        "alt_text": "Mini Servidor Lab 64GB para bancada local",
        "position": 0,
        "is_primary": True,
    },
    {
        "product_slug": "teclado-mecanico-compacto",
        "storage_key": "static/images/products/teclado-mecanico.svg",
        "alt_text": "Teclado Mecânico Compacto layout 75%",
        "position": 0,
        "is_primary": True,
    },
    {
        "product_slug": "teclado-mecanico-compacto",
        "storage_key": "static/images/products/teclado-mecanico-switches.svg",
        "alt_text": "Detalhe dos switches táteis do Teclado Mecânico Compacto",
        "position": 1,
        "is_primary": False,
    },
    {
        "product_slug": "monitor-ips-27",
        "storage_key": "static/images/products/monitor-ips-27.svg",
        "alt_text": "Monitor IPS 27 polegadas QHD",
        "position": 0,
        "is_primary": True,
    },
    {
        "product_slug": "mouse-ergonomico-vertical",
        "storage_key": "static/images/products/periferico-ergonomico.svg",
        "alt_text": "Mouse Ergonômico Vertical sem fio",
        "position": 0,
        "is_primary": True,
    },
    {
        "product_slug": "suporte-articulado-monitor",
        "storage_key": "static/images/products/monitor-ips-27.svg",
        "alt_text": "Suporte Articulado VESA para monitor",
        "position": 0,
        "is_primary": True,
    },
    {
        "product_slug": "headset-anc-profissional",
        "storage_key": "static/images/products/audio-headset.svg",
        "alt_text": "Headset ANC Profissional com microfone",
        "position": 0,
        "is_primary": True,
    },
    {
        "product_slug": "webcam-full-hd-60fps",
        "storage_key": "static/images/products/audio-headset.svg",
        "alt_text": "Webcam Full HD 60fps com tampa de privacidade",
        "position": 0,
        "is_primary": True,
    },
    {
        "product_slug": "microfone-condensador-usbc",
        "storage_key": "static/images/products/audio-headset.svg",
        "alt_text": "Microfone Condensador USB-C cardioide",
        "position": 0,
        "is_primary": True,
    },
    {
        "product_slug": "ssd-nvme-2tb-pcie4",
        "storage_key": "static/images/products/armazenamento-rede.svg",
        "alt_text": "SSD NVMe 2TB PCIe 4.0 M.2",
        "position": 0,
        "is_primary": True,
    },
    {
        "product_slug": "dock-usbc-11-em-1",
        "storage_key": "static/images/products/armazenamento-rede.svg",
        "alt_text": "Dock USB-C 11 em 1 com Ethernet e HDMI",
        "position": 0,
        "is_primary": True,
    },
    {
        "product_slug": "switch-gigabit-8-portas",
        "storage_key": "static/images/products/armazenamento-rede.svg",
        "alt_text": "Switch Gigabit 8 Portas metálico",
        "position": 0,
        "is_primary": True,
    },
)


def seed_initial_data(session: Session) -> SeedResult:
    categories_inserted = 0
    for item in INITIAL_CATEGORIES:
        statement = (
            pg_insert(Category)
            .values(
                name=item["name"],
                slug=item["slug"],
                description=item["description"],
            )
            .on_conflict_do_nothing(index_elements=["slug"])
            .returning(Category.id)
        )
        inserted_id = session.execute(statement).scalar_one_or_none()
        if inserted_id is not None:
            categories_inserted += 1

    categories_by_slug = {
        slug: category_id
        for category_id, slug in session.execute(select(Category.id, Category.slug)).all()
    }

    products_inserted = 0
    for product in INITIAL_PRODUCTS:
        category_slug = str(product["category_slug"])
        category_id = categories_by_slug[category_slug]
        product_statement = (
            pg_insert(Product)
            .values(
                category_id=category_id,
                name=product["name"],
                slug=product["slug"],
                description=product["description"],
                price_cents=product["price_cents"],
                stock_quantity=product["stock_quantity"],
                active=product["active"],
            )
            .on_conflict_do_nothing(index_elements=["slug"])
            .returning(Product.id)
        )
        inserted_product_id = session.execute(product_statement).scalar_one_or_none()
        if inserted_product_id is not None:
            products_inserted += 1

    products_by_slug = {
        slug: product_id
        for product_id, slug in session.execute(select(Product.id, Product.slug)).all()
    }

    images_inserted = 0
    for image in INITIAL_PRODUCT_IMAGES:
        product_slug = str(image["product_slug"])
        product_id = products_by_slug[product_slug]
        image_statement = (
            pg_insert(ProductImage)
            .values(
                product_id=product_id,
                storage_key=image["storage_key"],
                alt_text=image["alt_text"],
                position=image["position"],
                is_primary=image["is_primary"],
            )
            .on_conflict_do_nothing(index_elements=["product_id", "storage_key"])
            .returning(ProductImage.id)
        )
        inserted_image_id = session.execute(image_statement).scalar_one_or_none()
        if inserted_image_id is not None:
            images_inserted += 1

    session.commit()
    return SeedResult(
        categories_inserted=categories_inserted,
        products_inserted=products_inserted,
        images_inserted=images_inserted,
    )


def main() -> None:
    settings = get_settings()
    database = Database(settings.database_url)
    try:
        with database.session_factory() as session:
            result = seed_initial_data(session)
        print(
            f"Seed concluído: {result.categories_inserted} categorias inseridas, "
            f"{result.products_inserted} produtos inseridos, "
            f"{result.images_inserted} imagens inseridas."
        )
    finally:
        database.dispose()


if __name__ == "__main__":
    main()
