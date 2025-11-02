// src/Temperature.js
import React, { useEffect, useState } from "react";
import {
  Box,
  Heading,
  Text,
  Input,
  Button,
  VStack,
  HStack,
  SimpleGrid,
  Stat,
  StatLabel,
  StatNumber,
  StatHelpText,
  Card,
  CardBody,
  Badge,
  Alert,
  AlertIcon,
  Spinner,
  Flex,
  Divider,
  Table,
  Thead,
  Tbody,
  Tr,
  Th,
  Td,
} from "@chakra-ui/react";

// AGREGAR ESTOS COMPONENTES A Temperature.js

const InventarioBolsas = () => {
  const [stock, setStock] = useState(null);
  const [cargando, setCargando] = useState(false);
  const [mostrarReponer, setMostrarReponer] = useState(false);
  const [cantidadReponer, setCantidadReponer] = useState(50);

  const cargarStock = async () => {
    try {
      setCargando(true);
      const res = await fetch("http://localhost:8000/inventario/bolsas");
      const data = await res.json();
      setStock(data.inventario);
    } catch (err) {
      console.error("Error cargando stock:", err);
    } finally {
      setCargando(false);
    }
  };

  const reponerBolsas = async () => {
    try {
      setCargando(true);
      const res = await fetch(
        "http://localhost:8000/inventario/bolsas/reponer",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ cantidad: cantidadReponer }),
        }
      );
      const data = await res.json();

      if (data.status === "success") {
        // 🎯 ACTUALIZAR EL ESTADO INMEDIATAMENTE
        setStock(data.nuevo_stock); // ← ESTA LÍNEA ES CLAVE
        setMostrarReponer(false);
        setCantidadReponer(50);

        // 🎯 OPCIONAL: Mostrar notificación de éxito
        console.log("✅ Bolsas repuestas:", data.mensaje);
      }
    } catch (err) {
      console.error("Error reponiendo bolsas:", err);
    } finally {
      setCargando(false);
    }
  };

  useEffect(() => {
    cargarStock();
  }, []);

  if (cargando && !stock) {
    return (
      <Card bg="white" p={4} borderRadius="lg" boxShadow="md">
        <Flex align="center">
          <Spinner size="sm" mr={3} />
          <Text>Cargando inventario...</Text>
        </Flex>
      </Card>
    );
  }

  if (!stock) return null;

  return (
    <Card
      bg={stock.necesita_reposicion ? "orange.50" : "green.50"}
      borderLeft="4px"
      borderColor={stock.necesita_reposicion ? "orange.400" : "green.400"}
      p={4}
      borderRadius="lg"
      boxShadow="md"
    >
      <Flex justify="space-between" align="center" mb={2}>
        <Box>
          <Text fontWeight="bold" fontSize="lg">
            📦 Inventario de Bolsas
          </Text>
          <Text fontSize="2xl" fontWeight="bold">
            {stock.cantidad_actual}{" "}
            <Text as="span" fontSize="sm" color="gray.600">
              unidades
            </Text>
          </Text>
          <Text fontSize="sm" color="gray.600">
            Mínimo: {stock.minimo_stock} unidades
          </Text>
        </Box>

        <Badge
          colorScheme={stock.necesita_reposicion ? "orange" : "green"}
          fontSize="sm"
          p={1}
        >
          {stock.necesita_reposicion ? "⚠️ REPONER" : "✅ OK"}
        </Badge>
      </Flex>

      {stock.necesita_reposicion && (
        <Alert status="warning" borderRadius="md" mb={3} fontSize="sm">
          <AlertIcon />
          Stock bajo - Es necesario reponer
        </Alert>
      )}

      <Button
        colorScheme="blue"
        size="sm"
        onClick={() => setMostrarReponer(true)}
        isLoading={cargando}
      >
        ➕ Reponer Bolsas
      </Button>

      {/* MODAL PARA REPONER */}
      {mostrarReponer && (
        <Box mt={3} p={3} bg="gray.50" borderRadius="md">
          <Text fontWeight="bold" mb={2}>
            Reponer Bolsas
          </Text>
          <HStack>
            <Input
              type="number"
              value={cantidadReponer}
              onChange={(e) =>
                setCantidadReponer(parseInt(e.target.value) || 0)
              }
              size="sm"
              min="1"
            />
            <Button
              colorScheme="green"
              size="sm"
              onClick={reponerBolsas}
              isLoading={cargando}
            >
              Confirmar
            </Button>
            <Button
              size="sm"
              variant="outline"
              onClick={() => setMostrarReponer(false)}
            >
              Cancelar
            </Button>
          </HStack>
        </Box>
      )}
    </Card>
  );
};

const LotesTable = ({ lotes }) => {
  const [expandedEtapa, setExpandedEtapa] = React.useState(null);

  // Agrupar lotes por etapa
  const lotesPorEtapa = lotes.reduce((acc, lote) => {
    const etapa = lote.Etapa_Actual || "Sin etapa";
    if (!acc[etapa]) acc[etapa] = [];
    acc[etapa].push(lote);
    return acc;
  }, {});

  const etapasOrden = [
    "Pesado y limpieza",
    "Remojo y fermentación láctica",
    "Partido y separación de cáscara",
    "Cocción",
    "Inoculación",
    "Fermentación sólida",
    "Congelación",
    "Envasado al vacío",
  ];

  return (
    <Box bg="white" p={6} borderRadius="lg" boxShadow="md" mt={6}>
      <Heading size="md" mb={4} color="gray.700">
        📦 Estado de Todos los Lotes ({lotes.length})
      </Heading>

      <VStack spacing={4} align="stretch">
        {etapasOrden.map((etapa) => {
          const lotesEnEtapa = lotesPorEtapa[etapa] || [];
          const mostrarExpandir =
            lotesEnEtapa.length > 3 && etapa === "Envasado al vacío";
          const mostrarLotes =
            expandedEtapa === etapa
              ? lotesEnEtapa
              : mostrarExpandir
              ? lotesEnEtapa.slice(0, 3)
              : lotesEnEtapa;

          return (
            <Box
              key={etapa}
              border="1px solid"
              borderColor="gray.200"
              borderRadius="md"
              p={4}
            >
              <HStack justify="space-between" mb={2}>
                <Badge colorScheme="blue" fontSize="md" p={2}>
                  {etapa} ({lotesEnEtapa.length})
                </Badge>
                {mostrarExpandir && (
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() =>
                      setExpandedEtapa(expandedEtapa === etapa ? null : etapa)
                    }
                  >
                    {expandedEtapa === etapa
                      ? "Ver menos"
                      : `Ver todos (${lotesEnEtapa.length})`}
                  </Button>
                )}
              </HStack>

              {mostrarLotes.length === 0 ? (
                <Text
                  color="gray.500"
                  fontStyle="italic"
                  textAlign="center"
                  py={2}
                >
                  No hay lotes en esta etapa
                </Text>
              ) : (
                <Box overflowX="auto">
                  <Table variant="simple" size="sm">
                    <Thead>
                      <Tr>
                        <Th>Lote</Th>
                        <Th>Inicio</Th>
                        <Th>Peso Soja</Th>
                        <Th>Estado</Th>
                        <Th>Días</Th>
                      </Tr>
                    </Thead>
                    <Tbody>
                      {mostrarLotes.map((lote, index) => (
                        <Tr key={lote.ID_Lote || index}>
                          <Td fontWeight="bold">{lote.Codigo_Lote}</Td>
                          <Td>
                            {new Date(lote.Fecha_Inicio).toLocaleDateString()}
                          </Td>
                          <Td>{lote.Peso_Kg || "N/A"} kg</Td>
                          <Td>
                            <Badge
                              colorScheme={
                                lote.Estado === "en_proceso"
                                  ? "green"
                                  : lote.Estado === "finalizado"
                                  ? "blue"
                                  : "gray"
                              }
                            >
                              {lote.Estado || "en_proceso"}
                            </Badge>
                          </Td>
                          <Td>
                            {lote.Fecha_Inicio
                              ? Math.floor(
                                  (new Date() - new Date(lote.Fecha_Inicio)) /
                                    (1000 * 60 * 60 * 24)
                                )
                              : "N/A"}{" "}
                            días
                          </Td>
                        </Tr>
                      ))}
                    </Tbody>
                  </Table>
                </Box>
              )}
            </Box>
          );
        })}
      </VStack>
    </Box>
  );
};

const Temperature = () => {
  const [data, setData] = useState([]);
  const [query, setQuery] = useState("");
  const [chatLog, setChatLog] = useState([]);
  const [estadoSistema, setEstadoSistema] = useState(null);
  const [cargando, setCargando] = useState(false);
  const [lotes, setLotes] = useState([]);

  const channelId = 1326670;

  // --- FUNCIONES MEJORADAS ---

  const fetchData = async () => {
    try {
      const url = `https://api.thingspeak.com/channels/${channelId}/feeds.json?results=20`;
      const response = await fetch(url);
      const json = await response.json();

      const formattedData = json.feeds.map((feed) => ({
        time: feed.created_at.slice(11, 19),
        tempTempeh: parseFloat(feed.field1),
        tempAmbiente: parseFloat(feed.field2),
        humedadAmbiente: parseFloat(feed.field3),
        ppm: parseFloat(feed.field4),
        vol: parseFloat(feed.field5),
      }));

      setData(formattedData.reverse());
    } catch (err) {
      console.error("Error fetching data:", err);
    }
  };

  const fetchWithRetry = async (url, options = {}, retries = 3) => {
    for (let i = 0; i < retries; i++) {
      try {
        const response = await fetchWithTimeout(url, options, 8000);
        if (response.ok) return response;

        // Si es error 5xx, reintentar
        if (response.status >= 500) {
          console.log(`⚠️ Reintento ${i + 1} por error ${response.status}`);
          await new Promise((resolve) => setTimeout(resolve, 1000 * (i + 1)));
          continue;
        }

        return response; // Error 4xx no se reintenta
      } catch (error) {
        console.log(`❌ Error en intento ${i + 1}:`, error.message);
        if (i === retries - 1) throw error;
        await new Promise((resolve) => setTimeout(resolve, 1000 * (i + 1)));
      }
    }
  };

  const fetchWithTimeout = async (url, options = {}, timeout = 10000) => {
    const controller = new AbortController();
    const id = setTimeout(() => controller.abort(), timeout);

    try {
      const response = await fetch(url, {
        ...options,
        signal: controller.signal,
      });
      clearTimeout(id);
      return response;
    } catch (error) {
      clearTimeout(id);
      throw error;
    }
  };

  const cargarLotes = async () => {
    try {
      console.log("🔄 Intentando cargar lotes...");

      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 10000); // 10 segundos

      const res = await fetch("http://localhost:8000/listar_lotes", {
        signal: controller.signal,
      });

      clearTimeout(timeoutId);

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}: ${res.statusText}`);
      }

      const data = await res.json();
      console.log(`✅ Lotes cargados: ${data.lotes?.length || 0}`);
      setLotes(data.lotes || []);
    } catch (err) {
      console.error("❌ Error cargando lotes:", err.message);
      // Reintentar después de 3 segundos
      setTimeout(cargarLotes, 3000);
    }
  };

  useEffect(() => {
    fetchData();
    obtenerEstadoSistema();
    cargarLotes(); // ← ¡NUEVO!

    const interval = setInterval(fetchData, 30000);
    return () => clearInterval(interval);
  }, []);

  const obtenerEstadoSistema = async () => {
    try {
      const res = await fetch("http://localhost:8000/estado_actual");
      const estado = await res.json();
      setEstadoSistema(estado);
    } catch (err) {
      console.error("Error obteniendo estado:", err);
    }
  };

  const handleSend = async () => {
    if (!query.trim()) return;

    const userMsg = { sender: "user", text: query, timestamp: new Date() };
    setChatLog((prev) => [...prev, userMsg]);
    setCargando(true);

    // 🆕 DETECTAR CONSULTA AVANZADA
    const esConsultaAvanzada =
      query.toLowerCase().startsWith("/avanzada") ||
      query.toLowerCase().includes("consulta avanzada");

    try {
      let endpoint = "http://localhost:8000/chat";
      let body = { message: query };

      if (esConsultaAvanzada) {
        endpoint = "http://localhost:8000/consulta_avanzada";
        // Limpiar el comando del mensaje
        body.message = query
          .replace("/avanzada", "")
          .replace("consulta avanzada", "")
          .trim();
      }

      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });

      if (!res.ok) throw new Error(`HTTP error! status: ${res.status}`);

      const data = await res.json();

      const botMsg = {
        sender: "bot",
        text: esConsultaAvanzada
          ? `🧠 **CONSULTA AVANZADA** (Mistral + Neo4j)\n\n${data.response}`
          : data.response,
        intencion: data.intencion_detectada,
        timestamp: new Date(),
        esAvanzada: esConsultaAvanzada, // 🆕 Para estilos diferentes
      };

      setChatLog((prev) => [...prev, botMsg]);

      // Actualizar tabla después de ciertas acciones
      if (
        data.intencion_detectada === "nuevo_lote" ||
        data.intencion_detectada === "avanzar_etapa" ||
        data.intencion_detectada === "consultar_problema"
      ) {
        obtenerEstadoSistema();
        cargarLotes();
      }
    } catch (err) {
      console.error("🔴 Error completo:", err);
      const botMsg = {
        sender: "bot",
        text: "❌ Error conectando con el backend. Verificá que esté ejecutándose.",
        timestamp: new Date(),
      };
      setChatLog((prev) => [...prev, botMsg]);
    } finally {
      setCargando(false);
      setQuery("");
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  // --- RENDER ---
  const latest = data[data.length - 1] || {};

  return (
    <Box p={6} bg="gray.50" minH="100vh">
      <Heading mb={6} textAlign="center" color="blue.600">
        🍄 Dashboard UMAMI - Producción de Tempeh
      </Heading>

      {/* ALERTA DE ESTADO DEL SISTEMA */}
      {estadoSistema && (
        <Alert
          status={estadoSistema.lote_activo ? "success" : "info"}
          mb={4}
          borderRadius="md"
        >
          <AlertIcon />
          {estadoSistema.lote_activo ? (
            <Box>
              <Text fontWeight="bold">
                🎯 LOTE ACTIVO: {estadoSistema.detalles_lote.Codigo_Lote}
              </Text>
              <Text fontSize="sm">
                Etapa actual:{" "}
                <Badge colorScheme="green">
                  {estadoSistema.detalles_lote.Nombre_Etapa}
                </Badge>
              </Text>
            </Box>
          ) : (
            "🤖 No hay lote activo. ¡Creá uno nuevo para comenzar!"
          )}
        </Alert>
      )}

      <SimpleGrid columns={[1, 2, 3]} spacing={4} mb={6}>
        {/* SENSORES EXISTENTES */}
        <Card bg="blue.50" borderLeft="4px" borderColor="blue.400">
          <CardBody>
            <Stat>
              <StatLabel>Temperatura Tempeh</StatLabel>
              <StatNumber>{latest.tempTempeh ?? "--"} °C</StatNumber>
              <StatHelpText>Óptimo: 27-30°C</StatHelpText>
            </Stat>
          </CardBody>
        </Card>

        <Card bg="green.50" borderLeft="4px" borderColor="green.400">
          <CardBody>
            <Stat>
              <StatLabel>Temperatura Ambiente</StatLabel>
              <StatNumber>{latest.tempAmbiente ?? "--"} °C</StatNumber>
            </Stat>
          </CardBody>
        </Card>

        <Card bg="teal.50" borderLeft="4px" borderColor="teal.400">
          <CardBody>
            <Stat>
              <StatLabel>Humedad Ambiente</StatLabel>
              <StatNumber>{latest.humedadAmbiente ?? "--"} %</StatNumber>
              <StatHelpText>Óptimo: 60-70%</StatHelpText>
            </Stat>
          </CardBody>
        </Card>

        <Card bg="orange.50" borderLeft="4px" borderColor="orange.400">
          <CardBody>
            <Stat>
              <StatLabel>CO₂ (PPM)</StatLabel>
              <StatNumber>{latest.ppm ?? "--"}</StatNumber>
            </Stat>
          </CardBody>
        </Card>

        <Card bg="purple.50" borderLeft="4px" borderColor="purple.400">
          <CardBody>
            <Stat>
              <StatLabel>Volumen Producción</StatLabel>
              <StatNumber>{latest.vol ?? "--"} L</StatNumber>
            </Stat>
          </CardBody>
        </Card>

        <InventarioBolsas />

        {/* NUEVO: ESTADO DEL PROCESO */}
        <Card bg="yellow.50" borderLeft="4px" borderColor="yellow.400">
          <CardBody>
            <Stat>
              <StatLabel>Estado Proceso</StatLabel>
              <StatNumber>
                {estadoSistema?.lote_activo ? (
                  <Badge colorScheme="green" fontSize="1em">
                    ACTIVO
                  </Badge>
                ) : (
                  <Badge colorScheme="gray" fontSize="1em">
                    INACTIVO
                  </Badge>
                )}
              </StatNumber>
              <StatHelpText>
                {estadoSistema?.lote_activo
                  ? `Etapa: ${
                      estadoSistema.detalles_lote?.Nombre_Etapa || "N/A"
                    }`
                  : "Creá un nuevo lote"}
              </StatHelpText>
            </Stat>
          </CardBody>
        </Card>
      </SimpleGrid>

      <Divider my={6} />

      {/* CHAT MEJORADO */}
      <Box bg="white" p={6} borderRadius="lg" boxShadow="md">
        <Heading size="md" mb={4} color="gray.700">
          💬 Asistente Inteligente UMAMI
        </Heading>

        <Text fontSize="sm" color="gray.600" mb={4}>
          Podés: • 🆕 Crear nuevo lote • 🔄 Avanzar etapas • 🔧 Consultar
          problemas • 📖 Pedir procedimientos • 🧠{" "}
          <strong>Consulta avanzada con IA</strong>
        </Text>

        {/* HISTORIAL DE CHAT */}
        <VStack
          spacing={3}
          align="stretch"
          maxH="400px"
          overflowY="auto"
          mb={4}
          p={4}
          bg="gray.50"
          borderRadius="md"
          border="1px solid"
          borderColor="gray.200"
        >
          {chatLog.length === 0 ? (
            <Text textAlign="center" color="gray.500" py={8}>
              🤖 Hacé una pregunta sobre el proceso de tempeh...
            </Text>
          ) : (
            chatLog.map((msg, idx) => (
              <Box
                key={idx}
                alignSelf={msg.sender === "user" ? "flex-end" : "flex-start"}
                maxW="80%"
              >
                <Box
                  bg={
                    msg.sender === "user"
                      ? "blue.500"
                      : msg.esAvanzada
                      ? "purple.100"
                      : "gray.200"
                  } // 🆕 Color diferente para avanzadas
                  color={
                    msg.sender === "user"
                      ? "white"
                      : msg.esAvanzada
                      ? "purple.800"
                      : "gray.800"
                  } // 🆕 Texto diferente
                  p={3}
                  borderRadius="lg"
                  boxShadow="sm"
                  borderLeft={msg.esAvanzada ? "4px solid" : "none"} // 🆕 Borde destacado
                  borderColor={msg.esAvanzada ? "purple.400" : "transparent"}
                >
                  <Text whiteSpace="pre-line">{msg.text}</Text>
                  <Text fontSize="xs" opacity={0.7} mt={1}>
                    {msg.timestamp?.toLocaleTimeString() || ""}
                    {msg.intencion && ` • ${msg.intencion}`}
                    {msg.esAvanzada && " • 🧠 Mistral"}{" "}
                    {/* 🆕 Indicador de modelo */}
                  </Text>
                </Box>
              </Box>
            ))
          )}

          {cargando && (
            <Box alignSelf="flex-start" maxW="80%">
              <Box
                bg="purple.100"
                p={3}
                borderRadius="lg"
                borderLeft="4px solid"
                borderColor="purple.400"
              >
                <Flex align="center">
                  <Spinner size="sm" mr={2} color="purple.500" />
                  <Text color="purple.800">
                    {query.toLowerCase().includes("avanzada")
                      ? "🧠 Consultando Mistral + Neo4j..."
                      : "Procesando..."}
                  </Text>
                </Flex>
              </Box>
            </Box>
          )}
        </VStack>

        {/* INPUT MEJORADO */}
        <HStack>
          <Input
            placeholder="Ej: Crear nuevo lote con 500kg de soja..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyPress={handleKeyPress}
            size="lg"
          />
          <Button
            colorScheme="blue"
            onClick={handleSend}
            isLoading={cargando}
            loadingText="Enviando"
            size="lg"
            px={8}
          >
            Enviar
          </Button>
        </HStack>

        {/* EJEMPLOS RÁPIDOS */}
        <HStack mt={3} spacing={2} flexWrap="wrap">
          <Text fontSize="sm" color="gray.600">
            Ejemplos:
          </Text>
          <Button
            size="xs"
            variant="outline"
            onClick={() => setQuery("Nuevo lote con 200kg de soja")}
          >
            🆕 Nuevo lote
          </Button>
          <Button
            size="xs"
            variant="outline"
            onClick={() => setQuery("Problema con la temperatura")}
          >
            🔧 Problema temperatura
          </Button>
          <Button
            size="xs"
            variant="outline"
            onClick={() => setQuery("Cómo hago la fermentación")}
          >
            📖 Procedimiento
          </Button>
          <Button
            size="xs"
            variant="outline"
            colorScheme="purple"
            onClick={() => {
              if (query.trim()) {
                setQuery("/avanzada " + query);
                handleSend();
              } else {
                setQuery("/avanzada ");
                // No llamar a handleSend() aquí, dejar que el usuario complete
              }
            }}
          >
            🧠 Consulta Avanzada
          </Button>
        </HStack>
      </Box>

      {/* NUEVA TABLA DE LOTES */}
      <LotesTable lotes={lotes} onLoteUpdate={cargarLotes} />

      {/* INFORMACIÓN DEL SISTEMA */}
      <Box mt={6} p={4} bg="white" borderRadius="md" boxShadow="sm">
        <Text fontSize="sm" color="gray.600" textAlign="center">
          🍄 Sistema UMAMI - Producción Inteligente de Tempeh | Backend:{" "}
          {estadoSistema ? "✅ Conectado" : "❌ Desconectado"} | Sensores:{" "}
          {data.length > 0 ? "✅ Activos" : "❌ Inactivos"}
        </Text>
      </Box>
    </Box>
  );
};

export default Temperature;
