from fastmcp import FastMCP
from typing import List, Dict
import mysql.connector
from mysql.connector import Error


                                                                                #Configuracion DB

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "admin",
    "database": "telasDB"
}

mcp = FastMCP("TelasDB Server")


def get_connection():
    """
    Crea y devuelve una nueva conexión a la base de datos.

    Returns:
        mysql.connector.connection.MySQLConnection
    """
    return mysql.connector.connect(**DB_CONFIG)



#Recursos

@mcp.resource("clientes://all")
def listar_clientes() -> List[Dict]:
    """
    Obtiene la lista completa de clientes registrados.

    Returns:
        List[Dict]: Lista de clientes con sus datos principales.
    """
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM cliente")
    result = cursor.fetchall()

    cursor.close()
    conn.close()

    return result


@mcp.resource("productos://all")
def listar_productos() -> List[Dict]:
    """
    Devuelve todos los productos junto con su tipo de tela.

    Returns:
        List[Dict]: Productos con información extendida.
    """
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    query = """
        SELECT p.*, t.nombre AS tipoTela
        FROM producto p
        JOIN tipotela t ON p.tipoTelaID = t.tipoTelaID
    """

    cursor.execute(query)
    result = cursor.fetchall()

    cursor.close()
    conn.close()

    return result

@mcp.resource("inventario://producto/{producto_id}")
def consultar_inventario(producto_id: int) -> Dict:
    """
    Consulta el inventario total disponible en metros para un producto.

    Args:
        producto_id (int): ID del producto.

    Returns:
        Dict: Metros totales disponibles.
    """
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    query = """
        SELECT 
            COUNT(*) AS totalRollos,
            SUM(metrosRestantes) AS metrosDisponibles
        FROM inventariorollostela
        WHERE productoID = %s
    """

    cursor.execute(query, (producto_id,))
    result = cursor.fetchone()

    cursor.close()
    conn.close()

    return result


#Herramientas

@mcp.tool()
def registrar_cliente(nombre: str, tipo_cliente: str) -> Dict:
    """
    Registra un nuevo cliente.

    Args:
        nombre (str): Nombre del cliente.
        tipo_cliente (str): 'mayorista' o 'menudista'.

    Returns:
        Dict: Resultado de la operación.
    """
    if tipo_cliente not in ["mayorista", "menudista"]:
        raise ValueError("Tipo de cliente inválido.")

    conn = get_connection()
    cursor = conn.cursor()

    query = """
        INSERT INTO cliente (nombre, tipoCliente)
        VALUES (%s, %s)
    """

    cursor.execute(query, (nombre, tipo_cliente))
    conn.commit()

    cliente_id = cursor.lastrowid

    cursor.close()
    conn.close()

    return {
        "success": True,
        "clienteID": cliente_id,
        "message": "Cliente registrado correctamente."
    }


@mcp.tool()
def agregar_rollo(producto_id: int, metros: float) -> Dict:
    """
    Agrega un nuevo rollo al inventario.

    Args:
        producto_id (int): ID del producto.
        metros (float): Metros del rollo.

    Returns:
        Dict: Resultado de la operación.
    """
    conn = get_connection()
    cursor = conn.cursor()

    query = """
        INSERT INTO inventariorollostela (productoID, metrosRestantes)
        VALUES (%s, %s)
    """

    cursor.execute(query, (producto_id, metros))
    conn.commit()

    cursor.close()
    conn.close()

    return {
        "success": True,
        "message": "Rollo agregado correctamente."
    }


@mcp.tool()
def crear_venta(cliente_id: int, detalles: List[Dict]) -> Dict:
    """
    Crea una nueva venta con múltiples productos.

    Args:
        cliente_id (int): ID del cliente.
        detalles (List[Dict]): Lista de productos:
            - productoID (int)
            - metrosVendidos (float)
            - precioUnitario (float)

    Returns:
        Dict: Resultado de la venta.
    """
    conn = get_connection()
    cursor = conn.cursor()

    try:
        conn.start_transaction()

        # Crear venta
        cursor.execute(
            "INSERT INTO venta (clienteID) VALUES (%s)",
            (cliente_id,)
        )
        venta_id = cursor.lastrowid

        total = 0

        for item in detalles:
            producto_id = item["productoID"]
            metros = item["metrosVendidos"]
            precio = item["precioUnitario"]

            subtotal = metros * precio
            total += subtotal

            # Insertar detalle
            cursor.execute("""
                INSERT INTO detalleventa 
                (ventaID, productoID, metrosVendidos, precioUnitario, subtotal)
                VALUES (%s, %s, %s, %s, %s)
            """, (venta_id, producto_id, metros, precio, subtotal))

            # Actualizar inventario (simplificado)
            cursor.execute("""
                UPDATE inventariorollostela
                SET metrosRestantes = metrosRestantes - %s
                WHERE productoID = %s
                LIMIT 1
            """, (metros, producto_id))

        conn.commit()

        return {
            "success": True,
            "ventaID": venta_id,
            "total": total,
            "message": "Venta registrada correctamente."
        }

    except Error as e:
        conn.rollback()
        return {
            "success": False,
            "message": str(e)
        }

    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    mcp.run()
