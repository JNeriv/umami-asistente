// Nuevo componente LotesTable.jsx
import React from "react";
import {
  Table,
  Thead,
  Tbody,
  Tr,
  Th,
  Td,
  Badge,
  Box,
  Heading,
  Button,
  Collapse,
  VStack,
  Text,
  HStack
} from "@chakra-ui/react";

const LotesTable = ({ lotes, onLoteUpdate }) => {
  const [expandedEtapa, setExpandedEtapa] = React.useState(null);

  // Agrupar lotes por etapa
  const lotesPorEtapa = lotes.reduce((acc, lote) => {
    const etapa = lote.Etapa_Actual || 'Sin etapa';
    if (!acc[etapa]) acc[etapa] = [];
    acc[etapa].push(lote);
    return acc;
  }, {});

  const etapasOrden = [
    'Pesado y limpieza',
    'Remojo y fermentación láctica', 
    'Partido y separación de cáscara',
    'Cocción',
    'Inoculación',
    'Fermentación sólida',
    'Congelación',
    'Envasado al vacío'
  ];

  return (
    <Box bg="white" p={6} borderRadius="lg" boxShadow="md" mt={6}>
      <Heading size="md" mb={4} color="gray.700">
        📦 Estado de Todos los Lotes
      </Heading>

      <VStack spacing={4} align="stretch">
        {etapasOrden.map(etapa => {
          const lotesEnEtapa = lotesPorEtapa[etapa] || [];
          const mostrarExpandir = lotesEnEtapa.length > 3 && etapa === 'Envasado al vacío';
          const mostrarLotes = expandedEtapa === etapa ? lotesEnEtapa : (mostrarExpandir ? lotesEnEtapa.slice(0, 3) : lotesEnEtapa);

          return (
            <Box key={etapa} border="1px solid" borderColor="gray.200" borderRadius="md" p={4}>
              <HStack justify="space-between" mb={2}>
                <Badge colorScheme="blue" fontSize="md" p={2}>
                  {etapa} ({lotesEnEtapa.length})
                </Badge>
                {mostrarExpandir && (
                  <Button 
                    size="sm" 
                    variant="ghost" 
                    onClick={() => setExpandedEtapa(expandedEtapa === etapa ? null : etapa)}
                  >
                    {expandedEtapa === etapa ? 'Ver menos' : `Ver todos (${lotesEnEtapa.length})`}
                  </Button>
                )}
              </HStack>

              {mostrarLotes.length === 0 ? (
                <Text color="gray.500" fontStyle="italic" textAlign="center" py={2}>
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
                          <Td>{new Date(lote.Fecha_Inicio).toLocaleDateString()}</Td>
                          <Td>{lote.Peso_Kg} kg</Td>
                          <Td>
                            <Badge 
                              colorScheme={
                                lote.Estado === 'en_proceso' ? 'green' : 
                                lote.Estado === 'finalizado' ? 'blue' : 'red'
                              }
                            >
                              {lote.Estado}
                            </Badge>
                          </Td>
                          <Td>
                            {Math.floor((new Date() - new Date(lote.Fecha_Inicio)) / (1000 * 60 * 60 * 24))} días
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

export default LotesTable;