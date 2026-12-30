import apiClient from '@/services/apiClient';

/**
 * Centralized Navigation API service for role-aware workspace navigation metadata.
 */
export const navigationService = {
  async getNavigation() {
    const response = await apiClient.get('/navigation/');
    return response.data;
  },
};

export default navigationService;
